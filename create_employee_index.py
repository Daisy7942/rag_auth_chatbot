import os
from opensearchpy import OpenSearch
from dotenv import load_dotenv

load_dotenv()

client = OpenSearch(
    hosts=[{"host": os.getenv("OPENSEARCH_HOST"), "port": int(os.getenv("OPENSEARCH_PORT"))}],
    http_auth=(os.getenv("OPENSEARCH_USER"), os.getenv("OPENSEARCH_PW")),
    use_ssl=True,
    verify_certs=False,
    ssl_show_warn=False,
)

index_name = os.getenv("EMPLOYEE_INDEX_NAME")

mapping = {
    "settings": {
        "index": {
            "knn": True,
            "number_of_shards": 1,
            "number_of_replicas": 0
        }
    },
    "mappings": {
        "properties": {
            "emp_id": {"type": "keyword"},
            "name": {"type": "text"},
            "department": {"type": "keyword"},
            "position": {"type": "keyword"},
            "salary": {"type": "integer"},
            "security_level": {"type": "integer"},
            "text": {"type": "text"},
            "text_embedding": {
                "type": "knn_vector",
                "dimension": 1536,
                "method": {
                    "name": "hnsw",
                    "space_type": "l2",
                    "engine": "lucene"
                }
            }
        }
    }
}

if client.indices.exists(index=index_name):
    client.indices.delete(index=index_name)
    print(f"기존 인덱스 '{index_name}' 삭제 완료")

client.indices.create(index=index_name, body=mapping)
print(f"직원 데이터 인덱스 '{index_name}' 생성 완료")
