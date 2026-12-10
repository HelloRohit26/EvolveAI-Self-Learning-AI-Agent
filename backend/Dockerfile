# 1. Base: halka Python
FROM python:3.13-slim

# 2. Python ko batao: .pyc files mat banao, logs turant dikhao
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# 3. Container ke andar ka kaam ka folder
WORKDIR /app

# 4. Pehle SIRF requirements copy karke install karo (cache trick, neeche samjhaya hai)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5. Ab baaki code copy karo
COPY . .

# 6. Demo database image ke andar hi bana do (fixed seed, har baar same data)
RUN python data/make_demo_db.py

# 7. App port 8000 par chalega
EXPOSE 8000

# 8. Container start hote hi server chalao
CMD ["uvicorn", "src.api.app:app", "--host", "0.0.0.0", "--port", "8000"]