# Models

Everything in this folder except this file is ignored by git: a checkpoint is about 870 MB, and
GitHub rejects files over 100 MB.

The default checkpoint is expected at:

```
models/dpr-ft-bs16/
  finetune_question_encoder/   config.json, model.safetensors
  finetune_context_encoder/    config.json, model.safetensors
```

Copy it here from a teammate, or train one with `cmatch train --config configs/train_bs16.yaml`
and pass its folder with `--model-dir`. Without it, `cmatch rank` and the web demo use keyword
matching only.

`models/hub/` holds the original DPR models, their tokenizers and MiniLM (about 1 GB). The code
looks here and not in the shared Hugging Face cache in your home folder. Anything missing downloads
from Hugging Face on first use; after that, everything works offline.
