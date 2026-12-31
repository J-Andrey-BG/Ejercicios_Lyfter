# Tasks API

Local Flask CRUD exercise using Python 3.12. Open the folder in a terminal.

```bash
python -m pip install -r requirements.txt
python app.py
```

The server runs at http://127.0.0.1:5000. Open /tasks to see the list.
Each endpoint reads tasks.json next to app.py. Successful changes replace the file.
Run one server process at a time. The file starts with an empty list.


## Tests

Run `python -m pytest -q` from this folder. Tests use temporary files and leave
your tasks untouched. No running server is needed for the tests.
