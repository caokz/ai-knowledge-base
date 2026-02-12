"""
部署辅助脚本
用于初始化和部署Flink文档爬取系统

Author: AI Assistant
Date: 2025
"""

import os
import sys
import subprocess
import secrets
import argparse
from pathlib import Path
from typing import Dict, List
import json


class DeploymentHelper:
    """部署辅助工具"""

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.docker_dir = project_root / "docker"
        self.config_dir = project_root / "config"
        self.data_dir = project_root / "data"
        self.logs_dir = project_root / "logs"

    def init_project(self):
        """初始化项目目录结构"""
        print("Initializing project structure...")

        directories = [
            self.docker_dir,
            self.config_dir / "nginx",
            self.config_dir / "prometheus",
            self.config_dir / "grafana",
            self.data_dir / "output",
            self.data_dir / "pgvector",
            self.data_dir / "redis",
            self.data_dir / "crawl4ai-cache",
            self.logs_dir / "nginx",
            self.logs_dir / "dify",
            self.logs_dir / "crawl4ai",
        ]

        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
            print(f"  Created: {directory.relative_to(self.project_root)}")

        # 生成环境变量文件
        self._generate_env_file()

        # 复制配置文件
        self._copy_configs()

        print("\nProject initialized successfully!")
        print(f"Project root: {self.project_root}")

    def _generate_env_file(self):
        """生成环境变量文件"""
        env_file = self.docker_dir / ".env"
        env_example = self.docker_dir / ".env.example"

        if env_file.exists():
            print(f"  .env file already exists, skipping...")
            return

        # 生成随机密钥
        secret_key = secrets.token_hex(32)
        encryption_key = secrets.token_hex(16)
        db_password = secrets.token_urlsafe(16)
        redis_password = secrets.token_urlsafe(16)

        env_content = f"""# Auto-generated environment variables
# Generated: {__import__('datetime').datetime.now().isoformat()}

# Database
DB_PASSWORD={db_password}

# Redis
REDIS_PASSWORD={redis_password}

# Dify
SECRET_KEY={secret_key}
ENCRYPTION_KEY={encryption_key}

# Crawl4AI
CRAWL4AI_API_URL=http://crawl4ai:11235
CRAWL4AI_TIMEOUT=120

# Output
OUTPUT_DIR=/data/output

# Workflow
BATCH_SIZE=50
MAX_CONCURRENT=3

# Logging
LOG_LEVEL=INFO

# LLM (Configure your provider)
# OPENAI_API_KEY=your_key_here
# OPENAI_API_BASE=https://api.openai.com/v1
"""

        with open(env_file, "w") as f:
            f.write(env_content)

        # 保存凭据信息
        credentials_file = self.project_root / "credentials.txt"
        with open(credentials_file, "w") as f:
            f.write("# Generated Credentials - KEEP SAFE!\n\n")
            f.write(f"DB_PASSWORD={db_password}\n")
            f.write(f"REDIS_PASSWORD={redis_password}\n")
            f.write(f"SECRET_KEY={secret_key}\n")
            f.write(f"ENCRYPTION_KEY={encryption_key}\n")

        print(f"  Generated: {env_file.relative_to(self.project_root)}")
        print(f"  Saved credentials to: {credentials_file.relative_to(self.project_root)}")
        print(f"  WARNING: Keep credentials.txt secure and DO NOT commit to git!")

    def _copy_configs(self):
        """复制配置文件"""
        # Nginx配置
        nginx_src = self.project_root / "config" / "nginx" / "nginx.conf"
        nginx_dst = self.config_dir / "nginx" / "nginx.conf"
        if nginx_src.exists() and not nginx_dst.exists():
            import shutil
            shutil.copy(nginx_src, nginx_dst)
            print(f"  Copied: nginx.conf")

    def deploy(self, force=False):
        """部署服务"""
        print("\nDeploying services...")

        # 检查docker-compose.yml
        compose_file = self.docker_dir / "docker-compose.yml"
        if not compose_file.exists():
            print(f"  ERROR: docker-compose.yml not found at {compose_file}")
            return False

        # 检查.env文件
        env_file = self.docker_dir / ".env"
        if not env_file.exists():
            print(f"  ERROR: .env file not found. Run 'init' first.")
            return False

        os.chdir(self.docker_dir)

        # 构建并启动服务
        try:
            print("  Pulling latest images...")
            subprocess.run(
                ["docker-compose", "pull"],
                check=True,
                capture_output=True
            )

            print("  Building and starting services...")
            cmd = ["docker-compose", "up", "-d"]
            if force:
                cmd.append("--force-recreate")

            subprocess.run(cmd, check=True)

            print("\nServices deployed successfully!")
            return True

        except subprocess.CalledProcessError as e:
            print(f"  ERROR: Deployment failed: {e}")
            return False

    def status(self):
        """检查服务状态"""
        os.chdir(self.docker_dir)

        try:
            result = subprocess.run(
                ["docker-compose", "ps"],
                capture_output=True,
                text=True
            )
            print("\nService Status:")
            print(result.stdout)

            # 检查健康状态
            services = ["dify-web", "dify-api", "crawl4ai", "pgvector", "redis"]
            print("\nHealth Checks:")
            for service in services:
                healthy = self._check_service_health(service)
                status = "✓" if healthy else "✗"
                print(f"  {status} {service}")

        except subprocess.CalledProcessError as e:
            print(f"ERROR: Failed to check status: {e}")

    def _check_service_health(self, service: str) -> bool:
        """检查单个服务健康状态"""
        try:
            result = subprocess.run(
                ["docker", "inspect", "-f", "{{.State.Health.Status}}", service],
                capture_output=True,
                text=True
            )
            return "healthy" in result.stdout.lower() or result.stdout.strip() == ""
        except:
            return False

    def logs(self, service=None, follow=False):
        """查看日志"""
        os.chdir(self.docker_dir)

        cmd = ["docker-compose", "logs"]
        if follow:
            cmd.append("-f")
        if service:
            cmd.append(service)

        subprocess.run(cmd)

    def stop(self):
        """停止服务"""
        os.chdir(self.docker_dir)

        print("Stopping services...")
        subprocess.run(["docker-compose", "stop"], check=True)
        print("Services stopped.")

    def restart(self, service=None):
        """重启服务"""
        os.chdir(self.docker_dir)

        if service:
            print(f"Restarting {service}...")
            subprocess.run(["docker-compose", "restart", service], check=True)
        else:
            print("Restarting all services...")
            subprocess.run(["docker-compose", "restart"], check=True)

    def backup(self):
        """备份数据"""
        print("\nCreating backup...")

        backup_dir = self.project_root / "backups"
        timestamp = __import__('datetime').datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = backup_dir / timestamp

        backup_path.mkdir(parents=True, exist_ok=True)

        # 备份数据库
        print("  Backing up PostgreSQL...")
        subprocess.run([
            "docker-compose", "exec", "-T", "pgvector",
            "pg_dump", "-U", "postgres", "dify"
        ], stdout=open(backup_path / "dify_db.sql", "w"))

        # 备份Redis
        print("  Backing up Redis...")
        subprocess.run([
            "docker-compose", "exec", "-T", "redis",
            "redis-cli", "--raw", "SAVE"
        ])
        subprocess.run([
            "docker", "cp",
            "redis:/data/dump.rdb",
            str(backup_path / "redis_dump.rdb")
        ])

        # 备份输出文件
        print("  Backing up output files...")
        import shutil
        if (self.data_dir / "output").exists():
            shutil.make_archive(
                str(backup_path / "output"),
                "gztar",
                root_dir=self.data_dir,
                base_dir="output"
            )

        print(f"  Backup completed: {backup_path}")

    def cleanup(self, volumes=False):
        """清理资源"""
        os.chdir(self.docker_dir)

        print("\nCleaning up...")

        # 停止并删除容器
        subprocess.run(["docker-compose", "down"], check=True)

        if volumes:
            print("  Removing volumes...")
            subprocess.run(["docker-compose", "down", "-v"], check=True)

        print("Cleanup completed.")


def main():
    parser = argparse.ArgumentParser(
        description="Flink文档爬取系统 - 部署辅助工具"
    )
    parser.add_argument(
        "command",
        choices=["init", "deploy", "status", "logs", "stop", "restart", "backup", "cleanup"],
        help="命令"
    )
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).parent.parent,
        help="项目根目录"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="强制重新创建容器"
    )
    parser.add_argument(
        "--service",
        help="指定服务名称"
    )
    parser.add_argument(
        "--follow",
        "-f",
        action="store_true",
        help="跟踪日志输出"
    )
    parser.add_argument(
        "--volumes",
        action="store_true",
        help="同时删除数据卷"
    )

    args = parser.parse_args()

    helper = DeploymentHelper(args.project_root)

    if args.command == "init":
        helper.init_project()
    elif args.command == "deploy":
        helper.deploy(force=args.force)
    elif args.command == "status":
        helper.status()
    elif args.command == "logs":
        helper.logs(service=args.service, follow=args.follow)
    elif args.command == "stop":
        helper.stop()
    elif args.command == "restart":
        helper.restart(service=args.service)
    elif args.command == "backup":
        helper.backup()
    elif args.command == "cleanup":
        helper.cleanup(volumes=args.volumes)


if __name__ == "__main__":
    main()
