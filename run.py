"""Load local settings and serve as the entry point for running Flask locally.

TODO: Add multi-Contractor support
Add heavy customization to Contractor to allow for specialization
Add Calendar blocks to allow for easier scheduling
"""



from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv())

from app import create_app
app = create_app()

if __name__ == "__main__":
    app.run(debug=True)