"""Load local settings and serve as the entry point for running Flask locally.
TODO: 
Add Calendar blocks to allow for easier scheduling
Add auto-decline feature that auto-cancels appointments that are pending an hour before they are set (Make it an option for Contractor)
Add breaks for Contractors where it is not possible to schedule during those times (e.g. Thanksgiving)
"""



from dotenv import load_dotenv, find_dotenv
from app.extensions import scheduler
import atexit
load_dotenv(find_dotenv())

from app import create_app
app = create_app()

if __name__ == "__main__":
    scheduler.start()
    atexit.register(lambda: scheduler.shutdown())
    app.run(debug=True, use_reloader=False, port=5001, host="0.0.0.0")