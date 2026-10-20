---
{}
---
# Dataset Summary
This depository contains all the fine-tuning data for the [bge-m3](https://huggingface.co/BAAI/bge-m3) model, including:


| Dataset         |   Language   |
| --------------- | :----------: |
| MS MARCO        |   English    |
| NQ              |   English    |
| HotpotQA        |   English    |
| TriviaQA        |   English    |
| SQuAD           |   English    |
| COLIEE          |   English    |
| PubMedQA        |   English    |
| NLI from SimCSE |   English    |
| DuReader        |   Chinese    |
| mMARCO-zh       |   Chinese    |
| T2Ranking       |   Chinese    |
| Law-GPT         |   Chinese    |
| cMedQAv2        |   Chinese    |
| NLI-zh          |   Chinese    |
| LeCaRDv2        |   Chinese    |
| Mr.TyDi         | 11 languages |
| MIRACL          | 16 languages |
| MLDR            | 13 languages |


Note: The MLDR dataset here is the handled `train` set of the [MLDR dataset](https://huggingface.co/datasets/Shitao/MLDR). 

For more details, please refer to our [paper](https://arxiv.org/pdf/2402.03216.pdf).


# Dataset Structure
Each dataset has been split into multiple files according to the tokenized length of the text (tokenizer of bge-m3, i.e. tokenizer of [xlm-roberta-large](https://huggingface.co/FacebookAI/xlm-roberta-large)). For example, the MS MARCO dataset has been split into 8 files: `msmarco_len-0-500.jsonl`, `msmarco_len-500-1000.jsonl`, ..., `msmarco_len-6000-7000.jsonl`, `msmarco_len-7000-inf.jsonl`. All the files are in the `jsonl` format. Each line of the file is a json object. The following is an example of the json object:
    
```python
{"query": str, "pos": List[str], "neg":List[str]}
```


# Citation Information
```
@misc{bge-m3,
      title={BGE M3-Embedding: Multi-Lingual, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation}, 
      author={Jianlv Chen and Shitao Xiao and Peitian Zhang and Kun Luo and Defu Lian and Zheng Liu},
      year={2024},
      eprint={2402.03216},
      archivePrefix={arXiv},
      primaryClass={cs.CL}
}
```