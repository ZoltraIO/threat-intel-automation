FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./scripts/

# Scripts run as: python scripts/fetch_indicators.py && python scripts/brief.py
# The compose file sets the command. Nothing runs on build.
CMD ["python", "scripts/brief.py", "--help"]
