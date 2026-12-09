FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY situation situation
COPY app.py .
RUN useradd -m app && mkdir -p /app/data && chown app /app/data
USER app
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", \
     "--server.headless=true", "--browser.gatherUsageStats=false", "--server.enableXsrfProtection=true", \
     "--server.maxUploadSize=50"]
