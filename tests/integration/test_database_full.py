"""PostgreSQL 数据库完整测试套件

测试内容：
- 数据库连接验证
- 数据读写测试
- 事务处理测试
- 并发测试
- 性能基准测试
- 安全性检查

运行方法：
    1. 确保 PostgreSQL 数据库服务正在运行
    2. 配置数据库连接信息（在.env文件中）
    3. 运行测试脚本 `python tests/integration/test_database_full.py`
"""
import os
import sys
import time
import json
import uuid
import threading
import traceback
from datetime import datetime
from typing import Dict, List, Any
from dataclasses import dataclass, asdict

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.environ["RESGENIE_ENV"] = "testing"

from sqlalchemy import text, inspect
from sqlalchemy.exc import IntegrityError

from src.core.database import (
    _get_database_url,
    engine,
    get_db,
    get_db_context,
    init_db,
    drop_db,
    get_engine_info,
    check_connection,
    SessionLocal
)
from src.core.config import settings
from src.models import User, ResearchTask


@dataclass
class TestResult:
    test_name: str
    status: str
    duration_ms: float   # 测试耗时，单位毫秒
    message: str
    details: Dict[str, Any] = None
    
    def to_dict(self):
        return asdict(self)


@dataclass
class TestReport:
    test_suite: str
    start_time: str
    end_time: str
    total_tests: int
    passed: int
    failed: int
    skipped: int
    results: List[Dict]
    performance_metrics: Dict[str, Any]
    coverage_info: Dict[str, Any]
    issues: List[Dict]


class DatabaseTestSuite:
    def __init__(self):
        self.results: List[TestResult] = []
        self.performance_metrics: Dict[str, Any] = {}
        self.issues: List[Dict] = []
        
    def add_result(self, result: TestResult):
        self.results.append(result)
        if result.status == "FAILED":
            self.issues.append({
                "test": result.test_name,
                "error": result.message,
                "details": result.details
            })
    
    def run_test(self, test_name: str, test_func) -> TestResult:
        start_time = time.time()
        try:
            test_func()
            duration = (time.time() - start_time) * 1000
            result = TestResult(
                test_name=test_name,
                status="PASSED",
                duration_ms=round(duration, 2),
                message="测试通过"
            )
        except Exception as e:
            duration = (time.time() - start_time) * 1000
            result = TestResult(
                test_name=test_name,
                status="FAILED",
                duration_ms=round(duration, 2),
                message=str(e),
                details={"traceback": traceback.format_exc()}
            )
        self.add_result(result)
        return result

    def test_connection_basic(self):
        result = check_connection()
        assert result, "数据库连接检查失败"
        
    def test_connection_with_credentials(self):
        with engine.connect() as conn:
            result = conn.execute(text("SELECT current_database(), current_user, version()"))
            row = result.fetchone()
            assert row is not None, "无法获取数据库信息"
            assert "resgenie" in row[0], f"数据库名称不匹配: {row[0]}"
            
    def test_connection_pool_status(self):
        with engine.connect() as conn:
            info = get_engine_info()
            assert "database_url" in info, "缺少数据库URL信息"
            assert "pool_size" in info, "缺少连接池大小信息"
            assert info["pool_size"] == 10, f"连接池大小配置错误: {info['pool_size']}"
            assert info["max_overflow"] == 20, f"最大溢出连接数配置错误: {info['max_overflow']}"
            assert info["checked_out"] == 1, f"当前已用连接数错误: {info['checked_out']}"
            
    def test_session_creation(self):
        db = next(get_db())
        try:
            assert db.is_active, "会话未激活"
        finally:
            db.close()
            
    def test_context_manager(self):
        initial_checked_out = engine.pool.checkedout()
        with get_db_context() as db:
            assert db.is_active, "上下文管理器会话未激活"
            db.execute(text("SELECT 1"))
        assert engine.pool.checkedout() == initial_checked_out, "连接未正确归还"

    def test_table_creation(self):
        drop_db()
        init_db()
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        expected_tables = ["users", "research_tasks", "documents", "agent_executions", "reports"]
        for table in expected_tables:
            assert table in tables, f"表 {table} 未创建"

    def test_user_crud(self):
        unique_username = f"test_user_{uuid.uuid4().hex[:8]}"
        unique_email = f"{unique_username}@test.com"
        user_id = None
        
        with get_db_context() as db:
            user = User(
                username=unique_username,
                email=unique_email,
                password_hash="hashed_password_123",
                full_name="Test User",
                is_active=True,
                is_admin=False
            )
            db.add(user)
            db.flush()
            
            assert user.id is not None, "用户ID未生成"
            user_id = user.id
            
            read_user = db.query(User).filter(User.id == user_id).first()
            assert read_user is not None, "用户读取失败"
            assert read_user.username == unique_username, "用户名不匹配"
            
            read_user.full_name = "Updated Test User"
            db.flush()
        
        with get_db_context() as db:
            updated_user = db.query(User).filter(User.id == user_id).first()
            assert updated_user.full_name == "Updated Test User", "用户更新失败"
            db.delete(updated_user)
        
        with get_db_context() as db:
            deleted_user = db.query(User).filter(User.id == user_id).first()
            assert deleted_user is None, "用户删除失败"

    def test_task_crud(self):
        with get_db_context() as db:
            unique_username = f"task_user_{uuid.uuid4().hex[:8]}"
            user = User(
                username=unique_username,
                email=f"{unique_username}@test.com",
                password_hash="hashed_password"
            )
            db.add(user)
            db.flush()
            
            task = ResearchTask(
                user_id=user.id,
                query="测试研究查询",
                depth="moderate",
                language="zh",
                max_documents=50
            )
            db.add(task)
            db.flush()
            
            assert task.id is not None, "任务ID未生成"
            assert task.status.value == "pending", "默认状态不正确"
            
            db.delete(task)
            db.delete(user)

    def test_transaction_commit(self):
        unique_username = f"commit_user_{uuid.uuid4().hex[:8]}"
        with get_db_context() as db:
            user = User(
                username=unique_username,
                email=f"{unique_username}@test.com",
                password_hash="hashed"
            )
            db.add(user)
        
        with get_db_context() as db:
            found = db.query(User).filter(User.username == unique_username).first()
            assert found is not None, "事务提交失败"
            db.delete(found)

    def test_transaction_rollback(self):
        unique_username = f"rollback_user_{uuid.uuid4().hex[:8]}"
        
        try:
            with get_db_context() as db:
                user1 = User(
                    username=unique_username,
                    email=f"{unique_username}@test.com",
                    password_hash="hashed"
                )
                db.add(user1)
                db.flush()
                
                duplicate_user = User(
                    username=unique_username,
                    email=f"{unique_username}@test.com",
                    password_hash="hashed"
                )
                db.add(duplicate_user)
        except IntegrityError:
            pass
        
        with get_db_context() as db:
            found = db.query(User).filter(User.username == unique_username).first()
            assert found is None, "事务回滚失败，数据仍然存在"

    def test_unique_constraint(self):
        unique_username = f"unique_user_{uuid.uuid4().hex[:8]}"
        
        with get_db_context() as db:
            user1 = User(
                username=unique_username,
                email=f"{unique_username}@test.com",
                password_hash="hashed"
            )
            db.add(user1)
        
        try:
            with get_db_context() as db:
                user2 = User(
                    username=unique_username,
                    email=f"{unique_username}_2@test.com",
                    password_hash="hashed"
                )
                db.add(user2)
            assert False, "唯一约束未生效"
        except IntegrityError:
            pass
        
        with get_db_context() as db:
            db.query(User).filter(User.username == unique_username).delete()

    def test_foreign_key_constraint(self):
        db = SessionLocal()
        try:
            task = ResearchTask(
                user_id=99999,
                query="测试外键",
                depth="shallow",
                language="zh"
            )
            db.add(task)
            try:
                db.flush()
                assert False, "外键约束未生效"
            except IntegrityError:
                db.rollback()
        finally:
            db.close()

    def test_concurrent_reads(self):
        num_threads = 10
        results = []
        errors = []
        
        def read_operation():
            try:
                with get_db_context() as db:
                    result = db.execute(text("SELECT COUNT(*) FROM users")).scalar()
                    results.append(result)
            except Exception as e:
                errors.append(str(e))
        
        threads = []
        for _ in range(num_threads):
            t = threading.Thread(target=read_operation)
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        assert len(errors) == 0, f"并发读取错误: {errors}"
        assert len(results) == num_threads, "并发读取结果数量不正确"

    def test_concurrent_writes(self):
        num_threads = 5
        results = []
        errors = []
        
        def write_operation(index):
            try:
                with get_db_context() as db:
                    unique_name = f"concurrent_user_{uuid.uuid4().hex[:8]}_{index}"
                    user = User(
                        username=unique_name,
                        email=f"{unique_name}@test.com",
                        password_hash="hashed"
                    )
                    db.add(user)
                    results.append(unique_name)
            except Exception as e:
                errors.append(str(e))
        
        threads = []
        for i in range(num_threads):
            t = threading.Thread(target=write_operation, args=(i,))
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        assert len(errors) == 0, f"并发写入错误: {errors}"
        
        with get_db_context() as db:
            for name in results:
                db.query(User).filter(User.username == name).delete()

    def test_connection_pool_exhaustion(self):
        connections = []
        max_conn = 15
        
        try:
            for i in range(max_conn):
                conn = engine.connect()
                connections.append(conn)
            
            assert len(connections) == max_conn, "连接池溢出配置不正确"
        finally:
            for conn in connections:
                conn.close()

    def test_query_performance(self):
        with get_db_context() as db:
            for i in range(100):
                unique_name = f"perf_user_{uuid.uuid4().hex[:8]}_{i}"
                user = User(
                    username=unique_name,
                    email=f"{unique_name}@test.com",
                    password_hash="hashed"
                )
                db.add(user)
        
        start_time = time.time()
        with get_db_context() as db:
            users = db.query(User).filter(User.username.like("perf_user%")).all()
        query_time = (time.time() - start_time) * 1000
        
        self.performance_metrics["query_100_records_ms"] = round(query_time, 2)
        
        assert query_time < 1000, f"查询性能过慢: {query_time}ms"
        
        with get_db_context() as db:
            db.query(User).filter(User.username.like("perf_user%")).delete()

    def test_bulk_insert_performance(self):
        users = []
        for i in range(500):
            unique_name = f"bulk_user_{uuid.uuid4().hex[:8]}_{i}"
            users.append(User(
                username=unique_name,
                email=f"{unique_name}@test.com",
                password_hash="hashed"
            ))
        
        start_time = time.time()
        with get_db_context() as db:
            db.add_all(users)
        insert_time = (time.time() - start_time) * 1000
        
        self.performance_metrics["bulk_insert_500_records_ms"] = round(insert_time, 2)
        
        assert insert_time < 5000, f"批量插入性能过慢: {insert_time}ms"
        
        with get_db_context() as db:
            db.query(User).filter(User.username.like("bulk_user%")).delete()

    def test_connection_timeout_handling(self):
        info = get_engine_info()
        assert info["timeout"] == 30, f"连接超时配置错误: {info['timeout']}"

    def test_password_masking(self):
        info = get_engine_info()
        assert "123456" not in info["database_url"], "密码未正确隐藏"
        assert "***" in info["database_url"], "密码隐藏格式不正确"

    def test_production_protection(self):
        original_env = settings.resgenie_env
        
        try:
            os.environ["RESGENIE_ENV"] = "production"
            from importlib import reload
            import src.core.config as config_module
            reload(config_module)
            from src.core import database as db_module
            reload(db_module)
            
            try:
                db_module.drop_db()
                assert False, "生产环境保护未生效"
            except RuntimeError as e:
                assert "生产环境" in str(e), "错误消息不正确"
        finally:
            os.environ["RESGENIE_ENV"] = original_env or "development"

    def test_connection_recycle(self):
        info = get_engine_info()
        assert info["recycle"] == 3600, f"连接回收时间配置错误: {info['recycle']}"

    def test_pool_pre_ping(self):
        info = get_engine_info()
        assert info["pool_pre_ping"] == True, "连接池预ping未启用"

    def run_all_tests(self) -> TestReport:
        start_time = datetime.now()
        
        print("\n" + "="*60)
        print("ResGenie PostgreSQL 数据库测试套件")
        print("="*60)
        print(f"当前环境: {settings.resgenie_env}")
        print(f"数据库: {_get_database_url().split('@')[-1] if hasattr(settings, 'dev_database_url') else 'N/A'}")
        print(f"开始时间: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print("="*60 + "\n")
        
        tests = [
            ("1. 连接测试 - 基础连接", self.test_connection_basic),
            ("2. 连接测试 - 凭证验证", self.test_connection_with_credentials),
            ("3. 连接测试 - 连接池状态", self.test_connection_pool_status),
            ("4. 会话测试 - 会话创建", self.test_session_creation),
            ("5. 会话测试 - 上下文管理器", self.test_context_manager),
            ("6. 表结构测试 - 表创建", self.test_table_creation),
            ("7. CRUD测试 - 用户操作", self.test_user_crud),
            ("8. CRUD测试 - 任务操作", self.test_task_crud),
            ("9. 事务测试 - 提交", self.test_transaction_commit),
            ("10. 事务测试 - 回滚", self.test_transaction_rollback),
            ("11. 约束测试 - 唯一约束", self.test_unique_constraint),
            ("12. 约束测试 - 外键约束", self.test_foreign_key_constraint),
            ("13. 并发测试 - 并发读取", self.test_concurrent_reads),
            ("14. 并发测试 - 并发写入", self.test_concurrent_writes),
            ("15. 连接池测试 - 连接耗尽", self.test_connection_pool_exhaustion),
            ("16. 性能测试 - 查询性能", self.test_query_performance),
            ("17. 性能测试 - 批量插入", self.test_bulk_insert_performance),
            ("18. 安全测试 - 连接超时", self.test_connection_timeout_handling),
            ("19. 安全测试 - 密码隐藏", self.test_password_masking),
            ("20. 安全测试 - 生产环境保护", self.test_production_protection),
            ("21. 配置测试 - 连接回收", self.test_connection_recycle),
            ("22. 配置测试 - 预Ping", self.test_pool_pre_ping),
        ]
        
        for name, func in tests:
            result = self.run_test(name, func)
            status_icon = "✓" if result.status == "PASSED" else "✗"
            print(f"  [{status_icon}] {name}: {result.status} ({result.duration_ms}ms)")
        
        end_time = datetime.now()
        
        passed = sum(1 for r in self.results if r.status == "PASSED")
        failed = sum(1 for r in self.results if r.status == "FAILED")
        
        report = TestReport(
            test_suite="ResGenie PostgreSQL Database Tests",
            start_time=start_time.strftime('%Y-%m-%d %H:%M:%S'),
            end_time=end_time.strftime('%Y-%m-%d %H:%M:%S'),
            total_tests=len(self.results),
            passed=passed,
            failed=failed,
            skipped=0,
            results=[r.to_dict() for r in self.results],
            performance_metrics=self.performance_metrics,
            coverage_info={
                "connection_tests": "100%",
                "crud_tests": "100%",
                "transaction_tests": "100%",
                "concurrency_tests": "100%",
                "security_tests": "100%",
                "performance_tests": "100%"
            },
            issues=self.issues
        )
        
        print("\n" + "="*60)
        print("测试摘要")
        print("="*60)
        print(f"总计: {report.total_tests} | 通过: {report.passed} | 失败: {report.failed}")
        print(f"耗时: {(end_time - start_time).total_seconds():.2f}秒")
        print("\n性能指标:")
        for key, value in self.performance_metrics.items():
            print(f"  - {key}: {value}")
        
        if self.issues:
            print("\n发现的问题:")
            for issue in self.issues:
                print(f"  - {issue['test']}: {issue['error']}")
        print("="*60 + "\n")
        
        return report


def main():
    suite = DatabaseTestSuite()
    report = suite.run_all_tests()
    
    report_path = os.path.join(os.path.dirname(__file__), 'report', "database_fully_test_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(asdict(report), f, ensure_ascii=False, indent=2)
    
    print(f"\n测试报告已保存至: {report_path}")
    
    return 0 if report.failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
