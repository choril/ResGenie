"""生产环境负载和并发测试

模拟生产环境的高负载和并发场景：
- 高并发读写测试
- 连接池压力测试
- 长时间运行稳定性测试
- 资源消耗监控
- 响应时间分布分析

运行方式:
    1. 确保 PostgreSQL 数据库服务正在运行
    2. 配置数据库连接信息（在.env文件中）
    3. 运行测试脚本 `python tests/integration/test_load.py`
"""
import os
import sys
import time
import json
import uuid
import threading
import random
import statistics
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass, field

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.environ["RESGENIE_ENV"] = "testing"

from sqlalchemy import text

from src.core.database import (
    engine,
    get_db_context,
    get_engine_info
)
from src.models import User


@dataclass
class LoadTestMetrics:
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    response_times: List[float] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    def add_result(self, success: bool, response_time: float, error: str = None):
        self.total_requests += 1
        if success:
            self.successful_requests += 1
        else:
            self.failed_requests += 1
            if error:
                self.errors.append(error)
        self.response_times.append(response_time)
    
    def get_stats(self) -> Dict:
        if not self.response_times:
            return {}
        
        sorted_times = sorted(self.response_times)
        return {
            "total_requests": self.total_requests,
            "successful_requests": self.successful_requests,
            "failed_requests": self.failed_requests,
            "success_rate": round(self.successful_requests / self.total_requests * 100, 2) if self.total_requests > 0 else 0,
            "avg_response_time_ms": round(statistics.mean(self.response_times), 2),
            "min_response_time_ms": round(min(self.response_times), 2),
            "max_response_time_ms": round(max(self.response_times), 2),
            "median_response_time_ms": round(statistics.median(self.response_times), 2),
            "p95_response_time_ms": round(sorted_times[int(len(sorted_times) * 0.95)], 2) if len(sorted_times) > 20 else round(max(sorted_times), 2),
            "p99_response_time_ms": round(sorted_times[int(len(sorted_times) * 0.99)], 2) if len(sorted_times) > 100 else round(max(sorted_times), 2),
            "std_dev_ms": round(statistics.stdev(self.response_times), 2) if len(self.response_times) > 1 else 0,
        }


class ProductionLoadTest:
    def __init__(self):
        self.metrics = LoadTestMetrics()
        self.lock = threading.Lock()
        self.test_users: List[int] = []
        self.running = True
        
    def setup_test_data(self, num_users: int = 100):
        print(f"\n准备测试数据: 创建 {num_users} 个测试用户...")
        with get_db_context() as db:
            for i in range(num_users):
                unique_name = f"load_test_user_{uuid.uuid4().hex[:8]}_{i}"
                user = User(
                    username=unique_name,
                    email=f"{unique_name}@test.com",
                    password_hash="hashed_password",
                    full_name=f"Load Test User {i}"
                )
                db.add(user)
            db.flush()
            
            self.test_users = [u.id for u in db.query(User).filter(User.username.like("load_test_user%")).all()]
        print(f"已创建 {len(self.test_users)} 个测试用户: ")
        for user_id in self.test_users:
            print(f"  - {user_id}")
        
    def cleanup_test_data(self):
        print("\n清理测试数据...")
        with get_db_context() as db:
            deleted = db.query(User).filter(User.username.like("load_test_user%")).delete()
            deleted2 = db.query(User).filter(User.username.like("concurrent_user%")).delete()
            deleted3 = db.query(User).filter(User.username.like("stress_user%")).delete()
        print(f"已清理测试数据")

    def read_operation(self) -> Tuple[bool, float, str]:
        start_time = time.time()
        try:
            with get_db_context() as db:
                if self.test_users:
                    user_id = random.choice(self.test_users)
                    user = db.query(User).filter(User.id == user_id).first()
                else:
                    db.execute(text("SELECT 1")).scalar()
            return True, (time.time() - start_time) * 1000, None
        except Exception as e:
            return False, (time.time() - start_time) * 1000, str(e)

    def write_operation(self) -> Tuple[bool, float, str]:
        start_time = time.time()
        try:
            with get_db_context() as db:
                unique_name = f"concurrent_user_{uuid.uuid4().hex[:8]}"
                user = User(
                    username=unique_name,
                    email=f"{unique_name}@test.com",
                    password_hash="hashed"
                )
                db.add(user)
            return True, (time.time() - start_time) * 1000, None
        except Exception as e:
            return False, (time.time() - start_time) * 1000, str(e)

    def mixed_operation(self) -> Tuple[bool, float, str]:
        if random.random() < 0.7:
            return self.read_operation()
        else:
            return self.write_operation()

    def run_concurrent_test(self, num_threads: int, num_requests_per_thread: int, operation_type: str = "mixed"):
        print(f"\n{'='*60}")
        print(f"并发测试: {num_threads} 线程 x {num_requests_per_thread} 请求/线程")
        print(f"操作类型: {operation_type}")
        print(f"{'='*60}")
        
        self.metrics = LoadTestMetrics()
        
        operation_map = {
            "read": self.read_operation,
            "write": self.write_operation,
            "mixed": self.mixed_operation
        }
        operation = operation_map.get(operation_type, self.mixed_operation)
        
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = []
            for _ in range(num_threads * num_requests_per_thread):
                futures.append(executor.submit(operation))
            
            for future in as_completed(futures):
                success, response_time, error = future.result()
                with self.lock:
                    self.metrics.add_result(success, response_time, error)
        
        total_time = time.time() - start_time
        stats = self.metrics.get_stats()
        
        stats["total_time_seconds"] = round(total_time, 2)
        stats["requests_per_second"] = round(self.metrics.total_requests / total_time, 2)
        stats["concurrent_threads"] = num_threads
        stats["requests_per_thread"] = num_requests_per_thread
        stats["operation_type"] = operation_type
        
        return stats

    def run_connection_pool_stress_test(self):
        print(f"\n{'='*60}")
        print("连接池压力测试")
        print(f"{'='*60}")
        
        pool_info = get_engine_info()
        print(f"连接池配置: size={pool_info['pool_size']}, max_overflow={pool_info['max_overflow']}")
        
        max_connections = pool_info['pool_size'] + pool_info['max_overflow']
        connections = []
        errors = []
        
        start_time = time.time()
        
        try:
            for i in range(max_connections + 5):
                try:
                    conn = engine.connect()
                    connections.append(conn)
                    if i < max_connections:
                        print(f"  连接 {i+1}/{max_connections}: 成功")
                except Exception as e:
                    errors.append(str(e))
                    print(f"  连接 {i+1}: 失败 - {type(e).__name__}")
                    break
        finally:
            for conn in connections:
                conn.close()
        
        stats = {
            "pool_size": pool_info['pool_size'],
            "max_overflow": pool_info['max_overflow'],
            "theoretical_max": max_connections,
            "actual_connections_created": len(connections),
            "connection_errors": len(errors),
            "test_duration_ms": round((time.time() - start_time) * 1000, 2)
        }
        
        print(f"\n结果: 成功创建 {len(connections)} 个连接")
        return stats

    def run_sustained_load_test(self, duration_seconds: int = 30, requests_per_second: int = 50):
        print(f"\n{'='*60}")
        print(f"持续负载测试: {duration_seconds}秒, {requests_per_second} 请求/秒")
        print(f"{'='*60}")
        
        self.metrics = LoadTestMetrics()
        self.running = True
        
        def worker():
            while self.running:
                success, response_time, error = self.mixed_operation()
                with self.lock:
                    self.metrics.add_result(success, response_time, error)
        
        num_workers = min(requests_per_second, 20)
        threads = []
        
        start_time = time.time()
        
        for _ in range(num_workers):
            t = threading.Thread(target=worker, daemon=True)
            t.start()
            threads.append(t)
        
        time.sleep(duration_seconds)
        self.running = False
        
        for t in threads:
            t.join(timeout=2)
        
        total_time = time.time() - start_time
        stats = self.metrics.get_stats()
        
        stats["test_duration_seconds"] = duration_seconds
        stats["target_rps"] = requests_per_second
        stats["actual_rps"] = round(self.metrics.total_requests / total_time, 2)
        
        return stats

    def run_all_load_tests(self) -> Dict[str, Any]:
        print("\n" + "="*60)
        print("ResGenie 生产环境负载测试")
        print("="*60)
        print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        results = {}
        
        self.setup_test_data(100)
        
        try:
            print("\n--- 测试 1: 低并发读取 ---")
            results["low_concurrent_read"] = self.run_concurrent_test(
                num_threads=5, 
                num_requests_per_thread=20, 
                operation_type="read"
            )
            
            print("\n--- 测试 2: 中等并发混合操作 ---")
            results["medium_concurrent_mixed"] = self.run_concurrent_test(
                num_threads=10, 
                num_requests_per_thread=50, 
                operation_type="mixed"
            )
            
            print("\n--- 测试 3: 高并发写入 ---")
            results["high_concurrent_write"] = self.run_concurrent_test(
                num_threads=20, 
                num_requests_per_thread=25, 
                operation_type="write"
            )
            
            print("\n--- 测试 4: 极高并发混合操作 ---")
            results["extreme_concurrent_mixed"] = self.run_concurrent_test(
                num_threads=30, 
                num_requests_per_thread=20, 
                operation_type="mixed"
            )
            
            print("\n--- 测试 5: 连接池压力测试 ---")
            results["connection_pool_stress"] = self.run_connection_pool_stress_test()
            
            print("\n--- 测试 6: 持续负载测试 (15秒) ---")
            results["sustained_load"] = self.run_sustained_load_test(
                duration_seconds=15, 
                requests_per_second=100
            )
            
        finally:
            self.cleanup_test_data()
        
        print("\n" + "="*60)
        print("负载测试摘要")
        print("="*60)
        
        for test_name, stats in results.items():
            print(f"\n{test_name}:")
            if "success_rate" in stats:
                print(f"  成功率: {stats['success_rate']}%")
                print(f"  平均响应时间: {stats['avg_response_time_ms']}ms")
                print(f"  P95响应时间: {stats['p95_response_time_ms']}ms")
                if "requests_per_second" in stats:
                    print(f"  吞吐量: {stats['requests_per_second']} req/s")
            else:
                for key, value in stats.items():
                    print(f"  {key}: {value}")
        
        return results


def main():
    load_test = ProductionLoadTest()
    results = load_test.run_all_load_tests()
    
    report = {
        "test_suite": "ResGenie Production Load Tests",
        "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "results": results
    }
    
    report_path = os.path.join(os.path.dirname(__file__), "report", "load_test_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print(f"\n负载测试报告已保存至: {report_path}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
