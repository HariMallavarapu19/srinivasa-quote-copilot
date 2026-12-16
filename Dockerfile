FROM python:3.13-slim

WORKDIR /app

# Create a non-root user (required by Hugging Face Spaces)
RUN useradd -m -u 1000 user

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=user . .

# Ensure writable data and output directories exist
RUN mkdir -p /app/data /app/output && chown -R user:user /app/data /app/output

USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1

EXPOSE 7860

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]