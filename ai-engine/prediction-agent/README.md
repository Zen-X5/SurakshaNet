# Prediction Agent KB Ingestion

This folder contains the KB ingestion script that turns local flood knowledge files into Pinecone vectors using a local HuggingFace sentence-transformer model.

## Where to run it

Run everything from the repo root:

```powershell
cd E:\SurakshaNet
```

Then run the ingestion script from this folder. It will create the Pinecone serverless index in code if it does not exist:

```powershell
python ai-engine\prediction-agent\ingest_to_pinecone.py --index surakshanet-flood-kb --cloud aws --region us-east-1
```

## Required environment variables

Set this before running:

```powershell
$env:PINECONE_API_KEY="pc_your_key"
```

Optional overrides if your Pinecone project uses different serverless settings:

```powershell
$env:PINECONE_CLOUD="aws"
$env:PINECONE_REGION="us-east-1"
```

## Install dependencies

```powershell
python -m pip install -r ai-engine\prediction-agent\requirements.txt
```

If you are in Git Bash, use forward slashes instead of backslashes:
this is changepip install kaggle
```bash
python -m pip install -r ai-engine/prediction-agent/requirements.txt
```

## What the script does

- Reads text files from `ai-engine/prediction-agent/flood-data`
- Splits them into chunks
- Embeds them with `sentence-transformers/all-MiniLM-L6-v2`
- Creates the Pinecone serverless index if it does not exist
- Upserts chunk vectors with metadata

## Notes

- The script does not need OpenAI keys anymore.
- You still need a Pinecone API key.
- If you want a different embedding model, pass `--model <hf-model-name>`.
