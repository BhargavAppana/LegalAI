from database import init_v2
from services.semantic import build
if __name__=="__main__":
    init_v2()
    print("New passage embeddings:",build())
