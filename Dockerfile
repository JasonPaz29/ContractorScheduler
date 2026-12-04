# Use an official lightweight Python image
FROM python:3.15-slim

# Set environment variables to prevent Python from writing .pyc files
# and to ensure logs print immediately to the container console
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Set the working directory inside the container
WORKDIR /app

# Copy and install dependencies first to leverage Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of your Flask application code
COPY . .

# Expose the port Gunicorn will run on
EXPOSE 5001

# Start the Flask app with Gunicorn (replace 'app:app' with 'filename:flask_instance_name')
ENTRYPOINT ["sh", "/app/docker-entrypoint.sh"]
CMD ["python3", "run.py"]
