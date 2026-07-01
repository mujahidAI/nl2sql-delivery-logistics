import uvicorn
import os

if __name__ == "__main__":
    dev = os.getenv("DEV", "0") == "1"
    uvicorn.run(
        "app.api:app",
        host="0.0.0.0",
        port=8080,
        reload=dev,
        workers=1 if dev else 4,
    )
