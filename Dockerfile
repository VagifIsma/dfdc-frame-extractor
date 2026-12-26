FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR=/tmp/matplotlib
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
USER 10001
COPY frameFilter.py test_frames.py ./
CMD ["python", "-m", "unittest", "-v"]
