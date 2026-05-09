import json
import os
from openai import OpenAI
from opensearchpy import OpenSearch
from opensearchpy.helpers import bulk
from dotenv import load_dotenv

load_dotenv()

# OpenAI 설정
client_ai = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

client = OpenSearch(
    hosts=[{"host": os.getenv("OPENSEARCH_HOST"), "port": int(os.getenv("OPENSEARCH_PORT"))}],
    http_auth=(os.getenv("OPENSEARCH_USER"), os.getenv("OPENSEARCH_PW")),
    use_ssl=True,
    verify_certs=False,
    ssl_show_warn=False,
)

index_name = os.getenv("INDEX_NAME")

actions = []

print("문서 임베딩(OpenAI) 및 적재 시작...")

with open("data/hr_docs.jsonl", "r", encoding="utf-8") as f:
    for line in f:
        doc = json.loads(line)

        # 텍스트 임베딩 생성 (OpenAI text-embedding-3-small)
        content_to_embed = f"{doc['title']}\n{doc['text']}"
        response = client_ai.embeddings.create(
            input=content_to_embed,
            model="text-embedding-3-small"
        )
        embedding = response.data[0].embedding

        doc["text_embedding"] = embedding

        actions.append({
            "_index": index_name,
            "_id": doc["doc_id"],
            "_source": doc
        })

success, failed = bulk(client, actions)

print(f"적재 성공: {success}")
print(f"적재 실패: {failed}")