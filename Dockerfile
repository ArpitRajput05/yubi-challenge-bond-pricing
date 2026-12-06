FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# runs the invariant tests, then prices the sample book and benchmarks
CMD ["sh", "-c", "python -m pytest && python -m bondengine --input data/sample_bonds.csv --curve data/sample_curve.csv --output-dir outputs --bench 200000"]
