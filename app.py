import os
from openai import OpenAI
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from opensearchpy import OpenSearch
from dotenv import load_dotenv

load_dotenv()

# OpenAI 설정
client_ai = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

app = FastAPI()

# OpenSearch 클라이언트
client = OpenSearch(
    hosts=[{"host": os.getenv("OPENSEARCH_HOST"), "port": int(os.getenv("OPENSEARCH_PORT"))}],
    http_auth=(os.getenv("OPENSEARCH_USER"), os.getenv("OPENSEARCH_PW")),
    use_ssl=True,
    verify_certs=False,
    ssl_show_warn=False,
)

index_name = os.getenv("INDEX_NAME")
employee_index_name = os.getenv("EMPLOYEE_INDEX_NAME")


class ChatRequest(BaseModel):
    user_id: str
    department: str
    security_level: int
    question: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat")
def chat(req: ChatRequest):
    # 1. 질문 임베딩 생성 (OpenAI)
    try:
        response = client_ai.embeddings.create(
            input=req.question,
            model="text-embedding-3-small"
        )
        query_embedding = response.data[0].embedding
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Embedding error: {str(e)}")

    # 2. 검색 필터 설정 (문서/직원 공통)
    filters = [
        {
            "range": {
                "security_level": {
                    "lte": req.security_level
                }
            }
        }
    ]

    # 관리자급이 아니면 공통 문서 + 자기 부서 문서만 조회
    if req.security_level < 2:
        filters.append({
            "terms": {
                "department": ["공통", req.department]
            }
        })

    query = {
        "size": 3,
        "query": {
            "bool": {
                "must": [
                    {
                        "knn": {
                            "text_embedding": {
                                "vector": query_embedding,
                                "k": 3
                            }
                        }
                    }
                ],
                "filter": filters
            }
        }
    }

    # 3. OpenSearch 검색 수행 (두 인덱스 모두 검색)
    try:
        # 인덱스 리스트를 지정하여 멀티 인덱스 검색
        response_filtered = client.search(
            index=[index_name, employee_index_name],
            body=query
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Filtered Search error: {str(e)}")

    # 4. 권한 체크를 위한 마스터 검색 (필터 제외)
    query_master = {
        "size": 1,
        "query": {
            "knn": {
                "text_embedding": {
                    "vector": query_embedding,
                    "k": 1
                }
            }
        }
    }
    
    try:
        response_master = client.search(
            index=[index_name, employee_index_name],
            body=query_master
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Master Search error: {str(e)}")

    sources = []
    context_text = ""

    for hit in response_filtered["hits"]["hits"]:
        doc = hit["_source"]
        # 문서 정보 혹은 직원 정보 구성
        if "emp_id" in doc:
            source_info = {
                "type": "employee",
                "id": doc["emp_id"],
                "name": doc["name"],
                "department": doc["department"],
                "position": doc["position"],
                "salary": doc["salary"]
            }
            context_text += f"\n[직원정보: {doc['name']}]\n{doc['text']}\n"
        else:
            source_info = {
                "type": "document",
                "id": doc["doc_id"],
                "title": doc["title"],
                "category": doc["category"],
                "department": doc["department"]
            }
            context_text += f"\n[인사문서: {doc['title']}]\n{doc['text']}\n"
        
        sources.append(source_info)

    # 5. 응답 메시지 결정 및 LLM 답변 생성
    has_unauthorized_info = response_master["hits"]["total"]["value"] > 0
    
    if not sources:
        if has_unauthorized_info:
            answer = "요청하신 질문과 관련된 정보(인사문서 또는 직원정보)가 존재하지만, 귀하의 현재 보안 등급 또는 부서 권한으로는 열람할 수 없습니다."
        else:
            answer = "조회하신 내용과 관련된 문서나 직원 정보를 시스템 내에서 찾을 수 없습니다."
    else:
        prompt = f"""
당신은 회사의 인사팀 도우미입니다. 제공된 [참고 정보]의 내용만을 바탕으로 사용자의 질문에 친절하게 답하세요.
참고 정보에는 일반 인사 규정 문서와 특정 직원의 정보가 포함될 수 있습니다.

[참고 정보]
{context_text}

사용자 질문: {req.question}

답변:"""

        try:
            llm_response = client_ai.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "당신은 회사의 인사팀 도우미입니다."},
                    {"role": "user", "content": prompt}
                ]
            )
            answer = llm_response.choices[0].message.content.strip()
        except Exception as e:
            answer = f"답변 생성 중 오류가 발생했습니다: {str(e)}"

    return {
        "user_id": req.user_id,
        "question": req.question,
        "answer": answer,
        "sources": sources
    }