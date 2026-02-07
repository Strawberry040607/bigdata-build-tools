"""
Run the application
"""
import uvicorn

if __name__ == "__main__":
    import sys
    no_reload = "--no-reload" in sys.argv
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=not no_reload,
        reload_delay=1,
        reload_excludes=["*.db", "*.db-journal", "*.db-wal", "*.log", "*.pyc"],
    )
