# Airflow 2.10.4 + Java 17 + Spark 3.5.3
# 뉴스 데이터 배치 처리 파이프라인용

# 레지스트리 프리픽스 (개발: "" = Docker Hub, 프로덕션: 사설 레지스트리)
ARG REGISTRY_PREFIX=i14m104.p.ssafy.io:8088/ani-news/

FROM ${REGISTRY_PREFIX}apache/airflow:2.10.4-python3.11

# Java 17 설치 (Spark 실행 환경)
USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
    openjdk-17-jdk-headless \
    procps \
    curl \
    fontconfig \
    fonts-nanum \
    fonts-noto-cjk \
    && fc-cache -fv \
    && rm -rf /var/lib/apt/lists/*

# Java 환경변수 설정
ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
ENV PATH=$PATH:$JAVA_HOME/bin
ENV SPARK_HOME=/opt/spark
ENV PATH=$PATH:$SPARK_HOME/bin

# Spark 3.5.3 설치
RUN curl -fsSL https://archive.apache.org/dist/spark/spark-3.5.3/spark-3.5.3-bin-hadoop3.tgz \
    | tar xz -C /opt/ \
    && mv /opt/spark-3.5.3-bin-hadoop3 /opt/spark

# Spark 설정 파일 생성
RUN echo "spark.driver.host localhost" >> $SPARK_HOME/conf/spark-defaults.conf \
    && echo "spark.driver.bindAddress 127.0.0.1" >> $SPARK_HOME/conf/spark-defaults.conf

# 권한 설정
RUN chown -R airflow:root /opt/spark

# Python 패키지 설치
USER airflow
RUN pip install --no-cache-dir \
    pyspark==3.5.3 \
    confluent-kafka==2.6.1 \
    hdfs==2.7.3 \
    elasticsearch==8.17.1 \
    psycopg2-binary==2.9.10 \
    matplotlib==3.9.2 \
    konlpy==0.6.0 \
    JPype1==1.5.1 \
    python-dotenv==1.0.1 \
    great-expectations==1.3.0 \
    prometheus-client==0.21.0
