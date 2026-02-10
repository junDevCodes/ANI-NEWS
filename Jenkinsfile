// ============================================================
// ANI News Intelligence - CD 파이프라인
// Git Push → Build → Migrate → Deploy → Health Check
// ============================================================

pipeline {
    agent any

    environment {
        COMPOSE_FILES = '-f docker-compose.yml -f docker-compose.prod.yml'
        PROFILES = '--profile core --profile pipeline --profile monitoring'
        HEALTH_URL = 'http://localhost/api/v1/health/ready/'
    }

    options {
        timeout(time: 30, unit: 'MINUTES')
        disableConcurrentBuilds()
    }

    stages {
        stage('Checkout') {
            steps {
                echo '=== 소스 코드 가져오기 ==='
                checkout scm
            }
        }

        stage('Build') {
            steps {
                echo '=== Docker 이미지 빌드 ==='
                sh "docker compose ${COMPOSE_FILES} ${PROFILES} build --parallel"
            }
        }

        stage('Migrate') {
            steps {
                echo '=== 데이터베이스 마이그레이션 ==='
                sh "docker compose ${COMPOSE_FILES} ${PROFILES} run --rm backend python manage.py migrate --noinput"
            }
        }

        stage('Deploy') {
            steps {
                echo '=== 서비스 배포 ==='
                sh "docker compose ${COMPOSE_FILES} ${PROFILES} up -d --remove-orphans"
            }
        }

        stage('Health Check') {
            steps {
                echo '=== 헬스체크 ==='
                // 서비스 안정화 대기 후 헬스체크
                retry(5) {
                    sleep(time: 10, unit: 'SECONDS')
                    sh "curl -sf ${HEALTH_URL} || exit 1"
                }
                echo '=== 헬스체크 통과 ==='
            }
        }

        stage('Cleanup') {
            steps {
                echo '=== 미사용 이미지 정리 ==='
                sh 'docker image prune -f --filter "until=24h"'
            }
        }
    }

    post {
        success {
            echo '=== 배포 성공 ==='
        }
        failure {
            echo '=== 배포 실패 — 이전 버전으로 롤백 필요 ==='
            // 롤백: 이전 이미지로 복원
            sh "docker compose ${COMPOSE_FILES} ${PROFILES} up -d || true"
        }
        always {
            echo '=== 파이프라인 종료 ==='
        }
    }
}
