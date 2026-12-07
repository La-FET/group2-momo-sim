pipeline {
    agent any

    // Check GitHub for new commits every 5 minutes.
    triggers {
        pollSCM('H/5 * * * *')
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Set up Python') {
            steps {
                sh '''
                    python3 --version
                    python3 -m venv venv
                    . venv/bin/activate
                    pip install --upgrade pip
                    pip install -r requirements.txt
                    mkdir -p reports
                '''
            }
        }

        stage('Static Analysis (flake8)') {
            steps {
                sh '''
                    . venv/bin/activate
                    flake8 --output-file=reports/flake8.txt --tee
                '''
            }
        }

        stage('Unit Tests') {
            steps {
                sh '''
                    . venv/bin/activate
                    pytest -m unit -v --junitxml=reports/unit.xml \
                        --cov=app --cov-branch --cov-report=
                '''
            }
        }

        stage('Integration Tests') {
            steps {
                sh '''
                    . venv/bin/activate
                    pytest -m integration -v --junitxml=reports/integration.xml \
                        --cov=app --cov-branch --cov-append --cov-report=
                '''
            }
        }

        stage('System Tests') {
            steps {
                sh '''
                    . venv/bin/activate
                    pytest -m system -v --junitxml=reports/system.xml \
                        --cov=app --cov-branch --cov-append --cov-report=
                '''
            }
        }

        stage('Coverage Gate') {
            steps {
                sh '''
                    . venv/bin/activate
                    coverage report --show-missing --fail-under=85
                    coverage html -d reports/coverage
                '''
            }
        }
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: 'reports/*.xml'
            archiveArtifacts artifacts: 'reports/**', allowEmptyArchive: true
        }
        success {
            echo 'All checks passed - build is GREEN.'
        }
        failure {
            echo 'Build FAILED - see the stage that failed and the Test Result page.'
        }
    }
}
