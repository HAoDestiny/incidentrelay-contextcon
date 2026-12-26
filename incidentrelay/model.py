"""Local llama.cpp or explicitly authorized OpenAI-compatible model."""
import asyncio
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlparse
import httpx

SYSTEM=("Match an incident to one approved reference by its diagnostic evidence. "
        "Return exactly one code: F01 through F12, or ESCALATE. "
        "If diagnostic evidence does not establish a match, return ESCALATE. "
        "Do not give advice, explanations or additional text.")

def user_prompt(question,evidence):
    return "Incident:\n"+question+"\nApproved reference evidence:\n"+"\n".join(evidence)

def parsed_output(text):
    cleaned=text.strip().removesuffix("[end of text]").strip()
    if re.fullmatch(r"(?:F(?:0[1-9]|1[0-2])|ESCALATE)",cleaned):
        return cleaned,"Selected diagnostic evidence identifier." if cleaned!="ESCALATE" else "No sufficiently supported reference selected."
    return "ESCALATE","Model output was not one valid decision code."

class OpenAICompatible:
    def __init__(self, url, name, api_key=None):
        host=urlparse(url).hostname
        if host not in {"127.0.0.1","localhost","::1"} and os.environ.get("IR_ALLOW_REMOTE_MODEL") != "1":
            raise ValueError("Remote model disabled; configure an authorized free endpoint explicitly.")
        self.url=url.rstrip("/")+"/chat/completions"
        self.name=name
        self.key=api_key
    async def decide(self, question, evidence):
        start=time.perf_counter()
        headers={"Authorization":"Bearer "+self.key} if self.key else {}
        body={"model":self.name,"messages":[{"role":"system","content":SYSTEM},{"role":"user","content":user_prompt(question,evidence)}],
              "temperature":0,"max_tokens":12}
        async with httpx.AsyncClient(timeout=180) as client:
            r=await client.post(self.url,headers=headers,json=body); r.raise_for_status(); out=r.json()
        elapsed=time.perf_counter()-start
        decision,reason=parsed_output(out["choices"][0]["message"]["content"])
        usage=out.get("usage",{})
        return {"decision":decision,"reason":reason,"prompt_tokens":usage.get("prompt_tokens"),
                "completion_tokens":usage.get("completion_tokens"),"latency_ms":round(elapsed*1000,1),
                "model":self.name}

class LlamaCompletion:
    """No server or paid API needed. Qwen2.5 model with explicit ChatML formatting."""
    def __init__(self, executable, weights):
        self.bin=str(Path(executable).resolve())
        self.weights=str(Path(weights).resolve())
        if not Path(self.bin).is_file() or not Path(self.weights).is_file():
            raise ValueError("Llama executable or model weights missing")
        self.name=Path(self.weights).name
    async def decide(self, question,evidence):
        clean=lambda x:x.replace("<|","[|").replace("|>","|]")
        suffix="<think>\n\n</think>\n\n" if self.name.lower().startswith("qwen3") else ""
        prompt=f"<|im_start|>system\n{SYSTEM}<|im_end|>\n<|im_start|>user\n{clean(user_prompt(question,evidence))}<|im_end|>\n<|im_start|>assistant\n{suffix}"
        start=time.perf_counter()
        proc=await asyncio.create_subprocess_exec(self.bin,"-m",self.weights,"-t","4","-c","4096","--no-conversation","--simple-io","--no-display-prompt","--no-warmup","--perf","--temp","0","-n","12","-p",prompt,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
        try: stdout,stderr=await asyncio.wait_for(proc.communicate(),timeout=240)
        except asyncio.TimeoutError:
            proc.kill(); await proc.wait(); raise RuntimeError("Local model timed out") from None
        if proc.returncode!=0: raise RuntimeError(f"Local model failed, exit {proc.returncode}")
        logs=stderr.decode(errors="replace")
        # Record token counts from llama.cpp performance accounting, not estimates.
        pm=re.search(r"prompt eval time\s*=.*?/\s*(\d+) tokens",logs)
        cm=re.search(r"(?<!prompt )\beval time\s*=.*?/\s*(\d+) runs",logs)
        decision,reason=parsed_output(stdout.decode(errors="replace"))
        return {"decision":decision,"reason":reason,"prompt_tokens":int(pm.group(1)) if pm else None,
                "completion_tokens":int(cm.group(1)) if cm else None,"latency_ms":round((time.perf_counter()-start)*1000,1),
                "model":self.name}

def configured_model():
    if os.environ.get("IR_LLAMA_BIN"):
        return LlamaCompletion(os.environ["IR_LLAMA_BIN"],os.environ["IR_LLAMA_MODEL_PATH"])
    return OpenAICompatible(os.environ.get("IR_MODEL_URL","http://127.0.0.1:11434/v1"),
                           os.environ.get("IR_MODEL","qwen2.5:1.5b"),os.environ.get("IR_MODEL_KEY"))
