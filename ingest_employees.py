import os
import json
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

index_name = os.getenv("EMPLOYEE_INDEX_NAME")
jsonl_path = "data/employee_docs.jsonl"

actions = []

print(f"'{jsonl_path}'로부터 직원 데이터 읽기 및 임베딩 시작...")

if not os.path.exists(jsonl_path):
    print(f"에러: {jsonl_path} 파일이 존재하지 않습니다.")
    exit(1)

with open(jsonl_path, "r", encoding="utf-8") as f:
    for line in f:
        emp = json.loads(line.strip())
        
        # 검색을 위한 텍스트 구성
        text_content = f"{emp['name']} 사원은 {emp['department']}의 {emp['position']}입니다. 연봉은 {emp['salary']}만원입니다."
        emp["text"] = text_content
        
        # 임베딩 생성 (OpenAI)
        try:
            response = client_ai.embeddings.create(
                input=text_content,
                model="text-embedding-3-small"
            )
            emp["text_embedding"] = response.data[0].embedding
        except Exception as e:
            print(f"임베딩 생성 오류 (사번 {emp['emp_id']}): {e}")
            continue

        actions.append({
            "_index": index_name,
            "_id": emp["emp_id"],
            "_source": emp
        })

if actions:
    success, failed = bulk(client, actions)
    print(f"적재 성공: {success}")
    print(f"적재 실패: {failed}")
else:
    print("적재할 데이터가 없습니다.")
