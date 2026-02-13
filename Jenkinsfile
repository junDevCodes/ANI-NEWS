// ============================================================
// ANI News Intelligence - 모노레포 CD 파이프라인
// Harbor Registry: http://i14m104.p.ssafy.io:8088
// 배포: docker-compose.yml + docker-compose.prod.yml
// Git Push → 변경 감지 → 선택적 빌드/리로드 → Harbor Push → 배포
// ============================================================
//
// 🔨 이미지 빌드 필요 (Dockerfile 존재, Harbor Push)
//   - backend       : docker/backend/Dockerfile
//   - frontend      : docker/frontend/Dockerfile
//   - airflow       : docker/airflow/Dockerfile
//   - elasticsearch : docker/elasticsearch/Dockerfile
//
// 🔄 리로드만 (Volume 마운트, 재빌드 없음)
//   - DAG 파일        : data-pipeline/dags/ → airflow 컨테이너 볼륨
//   - Nginx 설정      : docker/nginx/nginx.prod.conf → nginx 볼륨
//   - Grafana 대시보드  : docker/grafana/ → grafana 볼륨
//   - Prometheus 설정  : docker/prometheus/prometheus.yml → prometheus 볼륨
//   - Kafka 토픽 초기화 : docker/kafka/init-topics.sh → kafka-init 볼륨
//   - ES 인덱스 초기화  : docker/elasticsearch/init-index.sh → es-init 볼륨
//
// 🚫 직접 빌드 안함 (베이스 이미지, Harbor 미러링)
//   - postgres (pgvector:pg16), redis, kafka, schema-registry
//   - hdfs-namenode, hdfs-datanode, kibana, jenkins
//   - prometheus, grafana, node_exporter, certbot, nginx:alpine
// ============================================================

pipeline {
    agent any

    environment {
        // Harbor Registry
        HARBOR_URL = 'i14m104.p.ssafy.io:8088'
        HARBOR_PROJECT = 'ani-news'
        HARBOR_CREDENTIALS = credentials('harbor-admin-credentials')

        // 운영 서버 프로젝트 경로 (호스트 기준)
        // Jenkins는 컨테이너 안에서 실행되지만, docker.sock 마운트로 호스트 Docker를 사용함
        // docker compose의 볼륨 마운트 (./data-pipeline, ./docker/nginx 등)가
        // 호스트의 이 경로 기준으로 해석되어야 하므로 여기서 실행해야 함
        DEPLOY_DIR = '/home/ubuntu/SSAFY_2nd_Semester_1_PJT'

        // docker compose (운영: base + prod 사용, DEPLOY_DIR에서 실행)
        COMPOSE_CMD = "cd ${DEPLOY_DIR} && docker compose -f docker-compose.yml -f docker-compose.prod.yml"

        // 배포 프로필 (cicd 제외 - Jenkins가 자기 자신을 재배포하면 안됨)
        DEPLOY_PROFILES = '--profile core --profile pipeline --profile monitoring'

        // Health Check
        HEALTH_URL = 'http://ani-backend:8000/api/v1/health/'

        // Frontend 빌드 변수
        VITE_API_BASE_URL = '/api/v1'
        VITE_GOOGLE_CLIENT_ID = credentials('vite-google-client-id')
    }

    options {
        timeout(time: 45, unit: 'MINUTES')
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    stages {
        // ============================================================
        // Stage 1: Git Checkout + 빌드 태그 생성
        // ============================================================
        stage('🔍 Git Checkout') {
            steps {
                echo '=== 소스 코드 체크아웃 ==='
                checkout scm

                script {
                    env.GIT_COMMIT_SHORT = sh(
                        script: 'git rev-parse --short HEAD',
                        returnStdout: true
                    ).trim()

                    env.BUILD_TAG = "${env.GIT_COMMIT_SHORT}-${env.BUILD_NUMBER}"
                    echo "빌드 태그: ${env.BUILD_TAG}"
                }
            }
        }

        // ============================================================
        // Stage 1.5: 소스 코드 → 호스트 배포 디렉토리 동기화
        // Jenkins 워크스페이스 (컨테이너 내부)에서
        // 호스트의 /home/ubuntu/SSAFY_2nd_Semester_1_PJT 로 복사
        // 이래야 docker compose의 볼륨 마운트 경로가 호스트에서 올바르게 해석됨
        // ============================================================
        stage('📁 배포 디렉토리 동기화') {
            steps {
                script {
                    echo "=== Jenkins 워크스페이스 → ${DEPLOY_DIR} 동기화 ==="
                    sh """
                        # 배포 디렉토리가 없으면 생성
                        mkdir -p ${DEPLOY_DIR}

                        # .env 파일 백업 (운영 환경변수 보존)
                        if [ -f ${DEPLOY_DIR}/.env ]; then
                            cp ${DEPLOY_DIR}/.env /tmp/.env.backup
                        fi

                        # 소스 코드 동기화 (덮어쓰기만, 기존 서버 파일 유지)
                        cp -a ${WORKSPACE}/. ${DEPLOY_DIR}/

                        # .env 복원
                        if [ -f /tmp/.env.backup ]; then
                            cp /tmp/.env.backup ${DEPLOY_DIR}/.env
                            rm -f /tmp/.env.backup
                        fi

                        # 불필요한 파일 정리
                        find ${DEPLOY_DIR} -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
                        find ${DEPLOY_DIR} -name '*.pyc' -delete 2>/dev/null || true

                        echo "✅ 동기화 완료: ${DEPLOY_DIR}"
                        ls -la ${DEPLOY_DIR}/docker-compose.yml
                        ls -la ${DEPLOY_DIR}/docker-compose.prod.yml
                    """
                }
            }
        }

        // ============================================================
        // Stage 2: 모노레포 변경 감지 → 빌드/리로드 계획 수립
        // ============================================================
        stage('📦 변경 감지 및 빌드 계획') {
            steps {
                script {
                    echo '=== 변경된 파일 분석 ==='

                    def changedFiles = sh(
                        script: '''
                            if [ -z "$(git rev-parse HEAD~1 2>/dev/null)" ]; then
                                echo "all"
                            else
                                git diff --name-only HEAD~1 HEAD || echo "all"
                            fi
                        ''',
                        returnStdout: true
                    ).trim()

                    echo "변경된 파일:\n${changedFiles}"

                    // ─── 🔨 이미지 빌드 플래그 (Harbor Push 필요) ───
                    env.BUILD_BACKEND = 'false'
                    env.BUILD_FRONTEND = 'false'
                    env.BUILD_AIRFLOW = 'false'
                    env.BUILD_ELASTICSEARCH = 'false'

                    // ─── 🔄 리로드 플래그 (Volume 마운트, 재빌드 불필요) ───
                    env.RELOAD_DAGS = 'false'
                    env.RELOAD_NGINX = 'false'
                    env.RELOAD_GRAFANA = 'false'
                    env.RELOAD_PROMETHEUS = 'false'
                    env.RELOAD_KAFKA_TOPICS = 'false'
                    env.RELOAD_ES_INIT = 'false'

                    // ─── 📊 데이터/설정 변경 플래그 ───
                    env.RELOAD_DATA = 'false'
                    env.NEEDS_MIGRATION = 'false'
                    env.RESTART_ALL = 'false'

                    // ─────────────────────────────────────
                    // 전체 재배포 조건: compose 파일 자체 변경
                    // ─────────────────────────────────────
                    if (changedFiles.contains('all') ||
                        changedFiles.contains('docker-compose.yml') ||
                        changedFiles.contains('docker-compose.prod.yml')) {

                        echo '⚠️ Compose 파일 변경 → 전체 재배포'
                        env.BUILD_BACKEND = 'true'
                        env.BUILD_FRONTEND = 'true'
                        env.BUILD_AIRFLOW = 'true'
                        env.BUILD_ELASTICSEARCH = 'true'
                        env.NEEDS_MIGRATION = 'true'

                    } else {
                        // ─── 🔨 이미지 빌드 감지 ───

                        // Backend: 소스코드 or Dockerfile 변경
                        if (changedFiles =~ /backend\/.*\.(py|txt)/ ||
                            changedFiles.contains('docker/backend/Dockerfile')) {
                            env.BUILD_BACKEND = 'true'
                        }
                        // Backend: migration 파일 변경
                        if (changedFiles =~ /backend\/.*\/migrations\//) {
                            env.NEEDS_MIGRATION = 'true'
                        }

                        // Frontend: 소스코드 or 설정 or Dockerfile 변경
                        if (changedFiles =~ /frontend\/(src|public|package|vite|tsconfig|index\.html)/ ||
                            changedFiles.contains('docker/frontend/Dockerfile')) {
                            env.BUILD_FRONTEND = 'true'
                        }

                        // Airflow: 파이프라인 코드 or Dockerfile 변경
                        // (batch, consumer, producer, common, config.py, requirements.txt)
                        if (changedFiles =~ /data-pipeline\/(batch|consumer|producer|common|config\.py|requirements\.txt)/ ||
                            changedFiles.contains('docker/airflow/Dockerfile')) {
                            env.BUILD_AIRFLOW = 'true'
                        }

                        // Elasticsearch: Dockerfile 변경 (커스텀 플러그인 등)
                        if (changedFiles.contains('docker/elasticsearch/Dockerfile')) {
                            env.BUILD_ELASTICSEARCH = 'true'
                        }

                        // ─── 🔄 리로드 감지 (Volume 마운트 → 재빌드 불필요) ───

                        // DAG 파일만 변경 → Airflow가 자동 감지 (볼륨 마운트)
                        if (changedFiles =~ /data-pipeline\/dags\/.*\.py/) {
                            env.RELOAD_DAGS = 'true'
                        }

                        // Nginx 설정 변경 → nginx -s reload
                        if (changedFiles.contains('docker/nginx/nginx.prod.conf')) {
                            env.RELOAD_NGINX = 'true'
                        }

                        // Grafana 대시보드/프로비저닝 변경 → Grafana 재시작
                        if (changedFiles =~ /docker\/grafana\/(dashboards|provisioning)/) {
                            env.RELOAD_GRAFANA = 'true'
                        }

                        // Prometheus 설정 변경 → SIGHUP으로 핫 리로드
                        if (changedFiles.contains('docker/prometheus/prometheus.yml')) {
                            env.RELOAD_PROMETHEUS = 'true'
                        }

                        // Kafka 토픽 초기화 스크립트 변경
                        if (changedFiles.contains('docker/kafka/init-topics.sh')) {
                            env.RELOAD_KAFKA_TOPICS = 'true'
                        }

                        // Elasticsearch 인덱스 초기화 스크립트 변경
                        if (changedFiles.contains('docker/elasticsearch/init-index.sh')) {
                            env.RELOAD_ES_INIT = 'true'
                        }

                        // ─── 📊 데이터/설정 변경 감지 ───

                        // 데이터셋만 변경 → 컨테이너 재시작 불필요
                        if (changedFiles =~ /data-pipeline\/datasets\//) {
                            env.RELOAD_DATA = 'true'
                        }

                        // .env 파일 변경 → 전체 서비스 재시작 필요
                        if (changedFiles =~ /\.env/) {
                            env.RESTART_ALL = 'true'
                        }
                    }

                    echo """
╔═══════════════════════════════════════════════════════════╗
║                   🚀 배포 계획 (Build Plan)                ║
╠═══════════════════════════════════════════════════════════╣
║ 🔨 [이미지 빌드 → Harbor Push → 컨테이너 재배포]
║   Backend:         ${env.BUILD_BACKEND}
║   Frontend:        ${env.BUILD_FRONTEND}
║   Airflow:         ${env.BUILD_AIRFLOW}
║   Elasticsearch:   ${env.BUILD_ELASTICSEARCH}
║
║ 🔄 [리로드만 - 볼륨 마운트, 재빌드 없음]
║   DAG 파일:        ${env.RELOAD_DAGS}
║   Nginx 설정:      ${env.RELOAD_NGINX}
║   Grafana:         ${env.RELOAD_GRAFANA}
║   Prometheus:      ${env.RELOAD_PROMETHEUS}
║   Kafka Topics:    ${env.RELOAD_KAFKA_TOPICS}
║   ES Index Init:   ${env.RELOAD_ES_INIT}
║
║ 📊 [데이터/설정]
║   데이터셋 변경:    ${env.RELOAD_DATA}
║   DB Migration:    ${env.NEEDS_MIGRATION}
║   전체 재시작(.env): ${env.RESTART_ALL}
╚═══════════════════════════════════════════════════════════╝
                    """

                    // 아무것도 변경 안된 경우 (docs/, README 등)
                    def hasWork = [
                        env.BUILD_BACKEND, env.BUILD_FRONTEND,
                        env.BUILD_AIRFLOW, env.BUILD_ELASTICSEARCH,
                        env.RELOAD_DAGS, env.RELOAD_NGINX,
                        env.RELOAD_GRAFANA, env.RELOAD_PROMETHEUS,
                        env.RELOAD_KAFKA_TOPICS, env.RELOAD_ES_INIT,
                        env.RELOAD_DATA, env.NEEDS_MIGRATION,
                        env.RESTART_ALL
                    ].any { it == 'true' }

                    if (!hasWork) {
                        echo '⏭️ 배포 대상 없음 (docs, README 등 비코드 변경)'
                        currentBuild.description = '⏭️ 스킵 - 비코드 변경'
                    }
                }
            }
        }

        // ============================================================
        // Stage 3: Harbor 로그인
        // ============================================================
        stage('🔐 Harbor 로그인') {
            when {
                expression {
                    env.BUILD_BACKEND == 'true' ||
                    env.BUILD_FRONTEND == 'true' ||
                    env.BUILD_AIRFLOW == 'true' ||
                    env.BUILD_ELASTICSEARCH == 'true'
                }
            }
            steps {
                script {
                    echo '=== Harbor Registry 로그인 ==='
                    sh """
                        echo '${HARBOR_CREDENTIALS_PSW}' | docker login ${HARBOR_URL} \
                            -u '${HARBOR_CREDENTIALS_USR}' --password-stdin
                    """
                }
            }
        }

        // ============================================================
        // Stage 4: 병렬 이미지 빌드 & Harbor Push
        // 커스텀 Dockerfile이 있는 4개 서비스만 빌드
        // ============================================================
        stage('🔨 병렬 빌드 & Harbor Push') {
            parallel {
                // ─── Backend ───
                // Dockerfile: docker/backend/Dockerfile (multi-stage, target: prod)
                // Context: . (프로젝트 루트 - backend/ 디렉토리 접근 필요)
                // 트리거: backend/**/*.py, backend/requirements.txt, Dockerfile
                stage('Backend') {
                    when {
                        expression { env.BUILD_BACKEND == 'true' }
                    }
                    steps {
                        script {
                            echo '=== Backend 빌드 & Push ==='
                            sh """
                                docker build -f ${DEPLOY_DIR}/docker/backend/Dockerfile \
                                    --target prod \
                                    --build-arg BUILDKIT_INLINE_CACHE=1 \
                                    -t ${HARBOR_URL}/${HARBOR_PROJECT}/backend:${BUILD_TAG} \
                                    -t ${HARBOR_URL}/${HARBOR_PROJECT}/backend:latest \
                                    ${DEPLOY_DIR}

                                docker push ${HARBOR_URL}/${HARBOR_PROJECT}/backend:${BUILD_TAG}
                                docker push ${HARBOR_URL}/${HARBOR_PROJECT}/backend:latest
                            """
                        }
                    }
                }

                // ─── Frontend ───
                // Dockerfile: docker/frontend/Dockerfile (multi-stage, target: prod)
                // Context: . (프로젝트 루트 - frontend/ 디렉토리 접근 필요)
                // 트리거: frontend/src/**, package.json, vite.config.ts 등
                stage('Frontend') {
                    when {
                        expression { env.BUILD_FRONTEND == 'true' }
                    }
                    steps {
                        script {
                            echo '=== Frontend 빌드 & Push ==='
                            sh """
                                docker build -f ${DEPLOY_DIR}/docker/frontend/Dockerfile \
                                    --target prod \
                                    --no-cache \
                                    --build-arg BUILDKIT_INLINE_CACHE=1 \
                                    --build-arg VITE_API_BASE_URL=${VITE_API_BASE_URL} \
                                    --build-arg VITE_GOOGLE_CLIENT_ID=${VITE_GOOGLE_CLIENT_ID} \
                                    -t ${HARBOR_URL}/${HARBOR_PROJECT}/frontend:${BUILD_TAG} \
                                    -t ${HARBOR_URL}/${HARBOR_PROJECT}/frontend:latest \
                                    ${DEPLOY_DIR}

                                docker push ${HARBOR_URL}/${HARBOR_PROJECT}/frontend:${BUILD_TAG}
                                docker push ${HARBOR_URL}/${HARBOR_PROJECT}/frontend:latest
                            """
                        }
                    }
                }

                // ─── Airflow ───
                // Dockerfile: docker/airflow/Dockerfile
                // Context: docker/airflow (Airflow 전용 컨텍스트)
                // 이미지 태그: ani-news-airflow:2.10.4 (base 버전 태그)
                // 트리거: data-pipeline/(batch|consumer|producer|common)/**
                // 주의: DAG만 변경된 경우는 빌드 안함 (볼륨 마운트)
                stage('Airflow') {
                    when {
                        expression { env.BUILD_AIRFLOW == 'true' }
                    }
                    steps {
                        script {
                            echo '=== Airflow 빌드 & Push ==='
                            sh """
                                docker build -f ${DEPLOY_DIR}/docker/airflow/Dockerfile \
                                    --build-arg BUILDKIT_INLINE_CACHE=1 \
                                    -t ${HARBOR_URL}/${HARBOR_PROJECT}/ani-news-airflow:${BUILD_TAG} \
                                    -t ${HARBOR_URL}/${HARBOR_PROJECT}/ani-news-airflow:2.10.4 \
                                    ${DEPLOY_DIR}/docker/airflow

                                docker push ${HARBOR_URL}/${HARBOR_PROJECT}/ani-news-airflow:${BUILD_TAG}
                                docker push ${HARBOR_URL}/${HARBOR_PROJECT}/ani-news-airflow:2.10.4
                            """
                        }
                    }
                }

                // ─── Elasticsearch ───
                // Dockerfile: docker/elasticsearch/Dockerfile
                // Context: . (프로젝트 루트)
                // 트리거: Dockerfile만 (init-index.sh는 리로드로 처리)
                stage('Elasticsearch') {
                    when {
                        expression { env.BUILD_ELASTICSEARCH == 'true' }
                    }
                    steps {
                        script {
                            echo '=== Elasticsearch 빌드 & Push ==='
                            sh """
                                docker build -f ${DEPLOY_DIR}/docker/elasticsearch/Dockerfile \
                                    --build-arg BUILDKIT_INLINE_CACHE=1 \
                                    -t ${HARBOR_URL}/${HARBOR_PROJECT}/elasticsearch:${BUILD_TAG} \
                                    -t ${HARBOR_URL}/${HARBOR_PROJECT}/elasticsearch:latest \
                                    ${DEPLOY_DIR}

                                docker push ${HARBOR_URL}/${HARBOR_PROJECT}/elasticsearch:${BUILD_TAG}
                                docker push ${HARBOR_URL}/${HARBOR_PROJECT}/elasticsearch:latest
                            """
                        }
                    }
                }
            }
        }

        // ============================================================
        // Stage 5: Database Migration
        // backend/*/migrations/ 변경 또는 전체 재배포시
        // ============================================================
        stage('💾 Database Migration') {
            when {
                expression { env.NEEDS_MIGRATION == 'true' }
            }
            steps {
                script {
                    echo '=== Django Database Migration ==='
                    sh """
                        ${COMPOSE_CMD} --profile core run --rm backend \
                            python manage.py migrate --noinput
                    """
                }
            }
        }

        // ============================================================
        // Stage 6: 볼륨 기반 리로드 (재빌드 없음)
        // 이 서비스들은 설정/데이터가 볼륨 마운트되어 있어서
        // 이미지 빌드 없이 리로드/재시작만으로 반영됨
        // ============================================================
        stage('📂 Volume 기반 리로드') {
            parallel {
                // DAG 파일 → data-pipeline/dags/ 볼륨 마운트
                // Airflow scheduler가 주기적으로 스캔하여 자동 반영
                stage('DAG 리로드') {
                    when {
                        expression { env.RELOAD_DAGS == 'true' }
                    }
                    steps {
                        script {
                            echo '=== DAG 파일 검증 (볼륨 자동 반영) ==='
                            sh """
                                ${COMPOSE_CMD} --profile pipeline exec -T airflow-scheduler \
                                    python -m py_compile /opt/airflow/dags/*.py || true

                                ${COMPOSE_CMD} --profile pipeline exec -T airflow-scheduler \
                                    airflow dags list-import-errors || true

                                echo '✅ DAG가 Volume으로 자동 반영됨 (scheduler가 주기적 스캔)'
                            """
                        }
                    }
                }

                // Nginx 설정 → docker/nginx/nginx.prod.conf 볼륨 마운트
                // nginx -s reload로 무중단 리로드
                stage('Nginx Reload') {
                    when {
                        expression { env.RELOAD_NGINX == 'true' }
                    }
                    steps {
                        script {
                            echo '=== Nginx 설정 리로드 (무중단) ==='
                            sh """
                                ${COMPOSE_CMD} --profile core exec -T nginx nginx -t
                                ${COMPOSE_CMD} --profile core exec -T nginx nginx -s reload
                                echo '✅ Nginx 리로드 완료'
                            """
                        }
                    }
                }

                // Grafana 대시보드 → docker/grafana/dashboards, provisioning 볼륨 마운트
                // 재시작으로 대시보드 반영
                stage('Grafana Reload') {
                    when {
                        expression { env.RELOAD_GRAFANA == 'true' }
                    }
                    steps {
                        script {
                            echo '=== Grafana Dashboard 리로드 ==='
                            sh """
                                ${COMPOSE_CMD} --profile monitoring restart grafana
                                echo '✅ Grafana 재시작 완료'
                            """
                        }
                    }
                }

                // Prometheus 설정 → docker/prometheus/prometheus.yml 볼륨 마운트
                // SIGHUP 시그널로 핫 리로드 (재시작 없이)
                stage('Prometheus Reload') {
                    when {
                        expression { env.RELOAD_PROMETHEUS == 'true' }
                    }
                    steps {
                        script {
                            echo '=== Prometheus 설정 핫 리로드 ==='
                            sh """
                                ${COMPOSE_CMD} --profile monitoring exec -T prometheus kill -HUP 1 || true
                                echo '✅ Prometheus 리로드 완료 (SIGHUP)'
                            """
                        }
                    }
                }

                // Kafka 토픽 초기화 → docker/kafka/init-topics.sh 볼륨 마운트
                // init 컨테이너 재실행
                stage('Kafka Topics 재초기화') {
                    when {
                        expression { env.RELOAD_KAFKA_TOPICS == 'true' }
                    }
                    steps {
                        script {
                            echo '=== Kafka 토픽 재초기화 ==='
                            sh """
                                ${COMPOSE_CMD} --profile pipeline rm -f kafka-init
                                ${COMPOSE_CMD} --profile pipeline run --rm kafka-init
                                echo '✅ Kafka 토픽 초기화 완료'
                            """
                        }
                    }
                }

                // ES 인덱스 초기화 → docker/elasticsearch/init-index.sh 볼륨 마운트
                // init 컨테이너 재실행
                stage('ES Index 재초기화') {
                    when {
                        expression { env.RELOAD_ES_INIT == 'true' }
                    }
                    steps {
                        script {
                            echo '=== Elasticsearch 인덱스 재초기화 ==='
                            sh """
                                ${COMPOSE_CMD} --profile core rm -f es-init
                                ${COMPOSE_CMD} --profile core run --rm es-init
                                echo '✅ ES 인덱스 초기화 완료'
                            """
                        }
                    }
                }
            }
        }

        // ============================================================
        // Stage 7: 데이터셋 변경 알림
        // data-pipeline/datasets/ 만 변경된 경우
        // → 컨테이너 재시작 불필요, 볼륨으로 이미 반영됨
        // ============================================================
        stage('� 데이터셋 변경 감지') {
            when {
                expression { env.RELOAD_DATA == 'true' }
            }
            steps {
                script {
                    echo """
╔═══════════════════════════════════════════════════════════╗
║  📊 datasets/ 변경 감지                                    ║
║  → 볼륨 마운트로 Airflow 컨테이너에 자동 반영됨              ║
║  → 컨테이너 재시작 불필요                                    ║
║  → 필요시 Airflow UI에서 관련 DAG를 수동 트리거하세요         ║
╚═══════════════════════════════════════════════════════════╝
                    """
                }
            }
        }

        // ============================================================
        // Stage 7.5: Pipeline Graceful Drain
        // Airflow 재시작 전 진행 중인 DAG 작업 완료 대기
        // 데이터 적재 중 컨테이너 재시작으로 인한 정합성 문제 방지
        // Fail-open: Airflow 미기동 시 즉시 통과 (curl 실패 → "0")
        // ============================================================
        stage('⏳ Pipeline Graceful Drain') {
            when {
                expression {
                    env.BUILD_AIRFLOW == 'true' || env.RESTART_ALL == 'true'
                }
            }
            steps {
                script {
                    echo '=== 데이터 파이프라인 안전 재시작 준비 ==='
                    echo '진행 중인 DAG 작업이 있으면 완료까지 대기합니다 (최대 5분).'

                    def drained = false

                    for (int i = 1; i <= 30; i++) {
                        def running = sh(
                            script: '''
                                curl -sf "http://ani-airflow-webserver:8080/api/v1/dags/~/dagRuns?state=running" \
                                    -u admin:admin 2>/dev/null \
                                    | grep -o '"total_entries" *: *[0-9]*' \
                                    | grep -o '[0-9]*' || echo "0"
                            ''',
                            returnStdout: true
                        ).trim()

                        if (running == '0' || running == '') {
                            echo '✅ 진행 중인 DAG 작업 없음 — 안전하게 재시작 가능'
                            drained = true
                            break
                        }

                        echo "⏳ 진행 중인 DAG 작업 ${running}개 — 완료 대기 (${i}/30)..."
                        sleep(time: 10, unit: 'SECONDS')
                    }

                    if (!drained) {
                        echo '⚠️ 대기 시간 초과 (5분) — 남은 작업이 있지만 배포를 진행합니다'
                    }
                }
            }
        }

        // ============================================================
        // Stage 8: 환경변수 변경 → 전체 서비스 재시작
        // .env 파일이 변경되면 모든 서비스가 영향받을 수 있음
        // ============================================================
        stage('🔄 환경변수 변경 - 전체 재시작') {
            when {
                expression { env.RESTART_ALL == 'true' }
            }
            steps {
                script {
                    echo '=== .env 변경 → 전체 서비스 재시작 ==='
                    // DEPLOY_PROFILES에 cicd 프로필이 없으므로 Jenkins는 영향 안 받음
                    sh """
                        ${COMPOSE_CMD} ${DEPLOY_PROFILES} down --remove-orphans || true
                        ${COMPOSE_CMD} ${DEPLOY_PROFILES} up -d
                    """
                    echo '✅ 전체 서비스 재시작 완료'
                }
            }
        }

        // ============================================================
        // Stage 9: 서비스 배포 (빌드된 이미지만 선택적 재배포)
        // Harbor에서 Pull → 해당 컨테이너만 재생성
        // --no-deps: 의존 서비스는 건드리지 않음
        // --force-recreate: 이미지가 같아도 컨테이너 강제 재생성
        // ============================================================
        stage('🚀 서비스 배포') {
            when {
                expression {
                    env.RESTART_ALL != 'true'  // 이미 전체 재시작 했으면 스킵
                }
            }
            steps {
                script {
                    echo '=== Harbor에서 이미지 Pull & 선택적 배포 ==='

                    def deployServices = []

                    if (env.BUILD_BACKEND == 'true') {
                        deployServices.add('backend')
                    }
                    if (env.BUILD_FRONTEND == 'true') {
                        deployServices.add('frontend')
                    }
                    if (env.BUILD_AIRFLOW == 'true') {
                        deployServices.addAll(['airflow-webserver', 'airflow-scheduler', 'airflow-worker'])
                    }
                    if (env.BUILD_ELASTICSEARCH == 'true') {
                        deployServices.add('elasticsearch')
                    }

                    if (deployServices.isEmpty()) {
                        echo '⏭️ 이미지 재배포 대상 없음 (리로드만 수행됨)'
                    } else {
                        def services = deployServices.join(' ')
                        echo "배포 대상 서비스: ${services}"

                        sh """
                            ${COMPOSE_CMD} ${DEPLOY_PROFILES} pull ${services}
                            ${COMPOSE_CMD} ${DEPLOY_PROFILES} up -d --no-deps --force-recreate ${services}
                        """

                        echo "✅ 배포 완료: ${services}"
                    }
                }
            }
        }

        // ============================================================
        // Stage 10: Health Check
        // 빌드/재배포된 서비스만 체크 (리로드만 한 경우 스킵)
        // ============================================================
        stage('🏥 Health Check') {
            steps {
                script {
                    if (env.BUILD_BACKEND == 'true' || env.RESTART_ALL == 'true') {
                        echo '=== Backend 헬스체크 ==='
                        retry(15) {
                            sleep(time: 5, unit: 'SECONDS')
                            sh "curl -sf ${HEALTH_URL} || exit 1"
                        }
                        echo '✅ Backend 정상'
                    }

                    if (env.BUILD_FRONTEND == 'true' || env.RESTART_ALL == 'true') {
                        echo '=== Frontend 헬스체크 ==='
                        retry(5) {
                            sleep(time: 3, unit: 'SECONDS')
                            sh 'curl -sf http://ani-frontend:80/ || exit 1'
                        }
                        echo '✅ Frontend 정상'
                    }

                    if (env.BUILD_AIRFLOW == 'true' || env.RESTART_ALL == 'true') {
                        echo '=== Airflow 헬스체크 (시작까지 최대 4분 대기) ==='
                        retry(24) {
                            sleep(time: 10, unit: 'SECONDS')
                            sh 'curl -sf http://ani-airflow-webserver:8080/health || exit 1'
                        }
                        echo '✅ Airflow 정상'
                    }

                    if (env.BUILD_ELASTICSEARCH == 'true' || env.RESTART_ALL == 'true') {
                        echo '=== Elasticsearch 헬스체크 ==='
                        retry(10) {
                            sleep(time: 5, unit: 'SECONDS')
                            sh 'curl -sf http://ani-elasticsearch:9200/_cluster/health || exit 1'
                        }
                        echo '✅ Elasticsearch 정상'
                    }
                }
            }
        }
    }

    // ============================================================
    // Post Actions
    // ============================================================
    post {
        success {
            script {
                def deployed = []
                if (env.BUILD_BACKEND == 'true') deployed.add('Backend')
                if (env.BUILD_FRONTEND == 'true') deployed.add('Frontend')
                if (env.BUILD_AIRFLOW == 'true') deployed.add('Airflow')
                if (env.BUILD_ELASTICSEARCH == 'true') deployed.add('Elasticsearch')

                def reloaded = []
                if (env.RELOAD_DAGS == 'true') reloaded.add('DAGs')
                if (env.RELOAD_NGINX == 'true') reloaded.add('Nginx')
                if (env.RELOAD_GRAFANA == 'true') reloaded.add('Grafana')
                if (env.RELOAD_PROMETHEUS == 'true') reloaded.add('Prometheus')
                if (env.RELOAD_KAFKA_TOPICS == 'true') reloaded.add('Kafka Topics')
                if (env.RELOAD_ES_INIT == 'true') reloaded.add('ES Index')

                def dataChanged = env.RELOAD_DATA == 'true' ? '예' : '아니오'
                def envChanged = env.RESTART_ALL == 'true' ? '예 (전체 재시작)' : '아니오'

                echo """
╔═══════════════════════════════════════════════════════════╗
║                   ✅ 배포 성공                             ║
╠═══════════════════════════════════════════════════════════╣
║ 🔨 이미지 재배포: ${deployed.isEmpty() ? '없음' : deployed.join(', ')}
║ 🔄 리로드:       ${reloaded.isEmpty() ? '없음' : reloaded.join(', ')}
║ 📊 데이터 변경:   ${dataChanged}
║ 🔄 .env 변경:    ${envChanged}
║ 🏷️ 빌드 태그:    ${env.BUILD_TAG}
╚═══════════════════════════════════════════════════════════╝
                """

                currentBuild.description = "✅ 배포:${deployed.isEmpty() ? '없음' : deployed.join(',')} | 리로드:${reloaded.isEmpty() ? '없음' : reloaded.join(',')}"
            }
        }

        failure {
            echo '❌ 배포 실패'
            script {
                // ⚠️ 롤백 시 절대 다른 서비스를 건드리면 안 됨
                // docker rm -f 로 전체 컨테이너를 죽이면 운영 서비스 전체가 다운됨
                // 단순히 compose up -d 로 중단된 서비스만 다시 시작 시도
                sh """
                    ${COMPOSE_CMD} ${DEPLOY_PROFILES} up -d || true
                """
                echo '⚠️ 복구 시도 완료 - 수동 확인 필요'
                currentBuild.description = "❌ 배포 실패 - 수동 확인 필요"
            }
        }

        always {
            sh "docker logout ${HARBOR_URL} || true"
        }
    }
}
