import os
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue

url = os.environ["QDRANT_URL"]
api_key = os.environ["QDRANT_API_KEY"]

client = QdrantClient(url=url, api_key=api_key)

print("Collections:")
try:
    cols = client.get_collections()
    for c in cols.collections:
        print(f"- {c.name}")
        info = client.get_collection(c.name)
        print(f"  Points: {info.points_count}")
except Exception as e:
    print(f"Error: {e}")

