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

index_name = os.getenv("INDEX_NAME")

user_security_level = 0
user_department = "개발팀"
question = "연봉"

query = {
    "query": {
        "bool": {
            "must": [
                {
                    "multi_match": {
                        "query": question,
                        "fields": ["title", "text"]
                    }
                }
            ],
            "filter": [
                {
                    "range": {
                        "security_level": {
                            "lte": user_security_level
                        }
                    }
                },
                {
                    "terms": {
                        "department": ["공통", user_department]
                    }
                }
            ]
        }
    }
}

response = client.search(
    index=index_name,
    body=query
)

for hit in response["hits"]["hits"]:
    source = hit["_source"]
    print(source["doc_id"], source["title"], source["security_level"], source["department"])