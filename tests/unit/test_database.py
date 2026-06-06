"""ResGenie PostgreSQL数据库模块功能测试

测试 src/core/database.py 模块的所有功能，包括：
- 数据库会话获取
- 数据库上下文管理
- 数据库初始化与清理
- 数据库连接管理

运行方式:
    python -m unittest tests.unit.test_database -v
"""
import os
os.environ["RESGENIE_ENV"] = "testing"

import unittest

from sqlalchemy import inspect

from src.core.database import (
    engine,
    get_db,
    get_db_context,
    init_db,
    drop_db,
    reset_db,
    get_engine_info,
    check_connection,
    close_all_connections,
)


class TestGetDb(unittest.TestCase):
    """数据库会话获取函数测试"""
    
    def setUp(self):
        """测试前准备"""
        pass
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_get_db_returns_session(self):
        """测试数据库会话获取"""
        db = next(get_db())
        self.assertIsNotNone(db, "数据库会话获取失败")
        db.close()
    
    def test_get_db_session_type(self):
        """测试数据库会话类型"""
        from sqlalchemy.orm import Session
        db = next(get_db())
        self.assertIsInstance(db, Session)
        db.close()


class TestGetDbContext(unittest.TestCase):
    """数据库上下文管理测试"""
    
    def setUp(self):
        """测试前准备"""
        pass
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_get_db_context_returns_session(self):
        """测试数据库上下文获取"""
        with get_db_context() as db:
            self.assertIsNotNone(db, "数据库上下文获取失败")
    
    def test_get_db_context_auto_close(self):
        """测试数据库上下文自动关闭"""
        from sqlalchemy import text
        initial_checked_out = engine.pool.checkedout()
        
        with get_db_context() as db:
            self.assertTrue(db.is_active)
            db.execute(text("SELECT 1"))
            self.assertGreater(engine.pool.checkedout(), initial_checked_out)
        
        self.assertEqual(engine.pool.checkedout(), initial_checked_out)


class TestInitDb(unittest.TestCase):
    """数据库初始化函数测试"""
    
    def setUp(self):
        """测试前准备：确保数据库为空"""
        drop_db()
    
    def tearDown(self):
        """测试后清理：清空数据库"""
        drop_db()
    
    def test_init_db_creates_tables(self):
        """测试数据库初始化创建表"""
        init_db()
        
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        
        self.assertIn("users", tables, "users表未创建")
        self.assertIn("research_tasks", tables, "research_tasks表未创建")
        self.assertIn("documents", tables, "documents表未创建")
        self.assertIn("agent_executions", tables, "agent_executions表未创建")
        self.assertIn("reports", tables, "reports表未创建")
    
    def test_init_db_idempotent(self):
        """测试数据库初始化幂等性"""
        init_db()
        init_db()
        
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        
        self.assertIn("users", tables)


class TestDropDb(unittest.TestCase):
    """数据库清理函数测试"""
    
    def setUp(self):
        """测试前准备：初始化数据库"""
        init_db()
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_drop_db_removes_tables(self):
        """测试数据库清理删除表"""
        drop_db()
        
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        
        self.assertNotIn("users", tables, "users表未删除")
        self.assertNotIn("research_tasks", tables, "research_tasks表未删除")
        self.assertNotIn("documents", tables, "documents表未删除")
        self.assertNotIn("agent_executions", tables, "agent_executions表未删除")
        self.assertNotIn("reports", tables, "reports表未删除")


class TestResetDb(unittest.TestCase):
    """数据库重置函数测试"""
    
    def setUp(self):
        """测试前准备"""
        drop_db()
    
    def tearDown(self):
        """测试后清理"""
        drop_db()
    
    def test_reset_db_creates_fresh_tables(self):
        """测试数据库重置创建新表"""
        init_db()
        reset_db()
        
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        
        self.assertIn("users", tables, "users表未创建")
        self.assertIn("research_tasks", tables, "research_tasks表未创建")
        self.assertIn("documents", tables, "documents表未创建")
        self.assertIn("agent_executions", tables, "agent_executions表未创建")
        self.assertIn("reports", tables, "reports表未创建")


class TestGetEngineInfo(unittest.TestCase):
    """数据库引擎信息获取函数测试"""
    
    def setUp(self):
        """测试前准备"""
        pass
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_get_engine_info_returns_dict(self):
        """测试引擎信息返回字典"""
        info = get_engine_info()
        self.assertIsInstance(info, dict)
    
    def test_get_engine_info_database_url(self):
        """测试引擎信息数据库URL"""
        info = get_engine_info()
        self.assertIn("***", info['database_url'], "数据库URL密码应该被隐藏")
    
    def test_get_engine_info_has_required_keys(self):
        """测试引擎信息包含必要字段"""
        info = get_engine_info()
        self.assertIn('database_url', info)
        self.assertIn('checked_out', info)


class TestCheckConnection(unittest.TestCase):
    """数据库连接检查函数测试"""
    
    def setUp(self):
        """测试前准备"""
        pass
    
    def tearDown(self):
        """测试后清理"""
        pass
    
    def test_check_connection_returns_true(self):
        """测试数据库连接检查返回True"""
        result = check_connection()
        self.assertTrue(result, "数据库连接检查失败")
    
    def test_check_connection_is_callable(self):
        """测试数据库连接检查可调用"""
        self.assertTrue(callable(check_connection))


class TestCloseAllConnections(unittest.TestCase):
    """关闭所有数据库连接函数测试"""
    
    def setUp(self):
        """测试前准备"""
        close_all_connections()
    
    def tearDown(self):
        """测试后清理"""
        close_all_connections()
    
    def test_close_all_connections_clears_pool(self):
        """测试关闭所有连接清空连接池"""
        conn = engine.connect()
        
        info_before = get_engine_info()
        self.assertGreaterEqual(info_before['checked_out'], 1, "连接未建立")
        
        close_all_connections()
        
        info_after = get_engine_info()
        self.assertEqual(info_after['checked_out'], 0, "连接池未清空")
    
    def test_close_all_connections_engine_still_usable(self):
        """测试关闭连接后引擎仍可用"""
        conn = engine.connect()
        conn.close()
        close_all_connections()
        
        self.assertTrue(check_connection(), "引擎无法创建新连接")


if __name__ == "__main__":
    unittest.main()
