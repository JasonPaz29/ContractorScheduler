"""Load local settings and serve as the entry point for running Flask locally.

TODO: Add multi-Contractor support
Add heavy customization to Contractor to allow for specialization
Add Calendar blocks to allow for easier scheduling
Add auto-decline feature that auto-cancels appointments that are pending an hour before they are set (Make it an option for Contractor)
Add breaks for Contractors where it is not possible to schedule during those times (e.g. Thanksgiving)
"""



from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv())

from app import create_app
app = create_app()

if __name__ == "__main__":
    app.run(debug=True)