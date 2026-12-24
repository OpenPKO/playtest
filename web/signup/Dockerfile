FROM python:3-slim
RUN pip install --no-cache-dir "psycopg[binary]==3.3.9"
COPY signup.py gm_commands.py /app/
COPY static /app/static
USER nobody
CMD ["python", "-u", "/app/signup.py"]
