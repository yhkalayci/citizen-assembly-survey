FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# Set PYTHONPATH to include the inner app directory so imports work correctly
ENV PYTHONPATH="/app/app:$PYTHONPATH"
ENV PYTHONUNBUFFERED=1

# Collect static files during build
RUN python app/manage.py collectstatic --noinput

# Expose port (not strictly needed with socket, but good for docs)
EXPOSE 8000

# Run the application with Gunicorn via socket, ensuring logs go to console
CMD ["gunicorn", "app.wsgi:application", "--bind", "unix:/sock/django.sock", "--access-logfile", "-", "--error-logfile", "-", "--log-level", "info"]
