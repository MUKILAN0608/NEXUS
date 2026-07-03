"""Root-level main entry point for dashboard."""
if __name__ == "__main__":
    import sys
    import streamlit.cli
    sys.argv = ["streamlit", "run", "dashboard/app.py"]
    streamlit.cli.main()
