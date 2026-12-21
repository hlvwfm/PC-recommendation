"""Chạy notebook với kernel Python trong môi trường của dự án."""
from pathlib import Path
import os
import sys

import nbformat
from nbclient import NotebookClient


def main():
    root=Path(__file__).resolve().parents[1]
    os.environ["PATH"]=str(Path(sys.executable).parent)+os.pathsep+os.environ["PATH"]
    for file in sorted((root/"notebooks").glob("*.ipynb")):
        notebook=nbformat.read(file,as_version=4)
        executed=NotebookClient(notebook,timeout=180,kernel_name="python3",resources={"metadata":{"path":str(root)}}).execute()
        nbformat.write(executed,file)
        print("PASS",file.name)


if __name__=="__main__":
    main()
