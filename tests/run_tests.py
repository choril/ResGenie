"""自定义测试运行器

提供更友好的测试输出格式

运行方式:
    python tests/run_tests.py
    python tests/run_tests.py --verbose
    python tests/run_tests.py --unit
    python tests/run_tests.py --integration
"""
import os
import sys
import time
import unittest
from argparse import ArgumentParser

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["RESGENIE_ENV"] = "testing"

class ColoredTextTestResult(unittest.TextTestResult):
    """彩色测试结果"""
    
    COLORS = {
        'pass': '\033[92m',  # 绿色
        'fail': '\033[91m',  # 红色
        'error': '\033[93m',  # 黄色
        'skip': '\033[90m',   # 灰色
        'header': '\033[95m',  # 紫色
        'reset': '\033[0m',   # 重置颜色
        'bold': '\033[1m',    # 加粗
        'cyan': '\033[96m',    # 青色
    }
    
    def __init__(self, stream, descriptions, verbosity):
        super().__init__(stream, descriptions, verbosity=0)
        self._verbosity = verbosity
        self.test_count = 0
        self.pass_count = 0
        self.fail_count = 0
        self.error_count = 0
        self.skip_count = 0
        self.start_time = None
        self.failures_detail = []
        self.errors_detail = []
    
    def startTestRun(self):
        super().startTestRun()
        self.start_time = time.time()
        self.stream.writeln()
        self.stream.writeln(f"{self.COLORS['bold']}{'*'*26}{self.COLORS['reset']}")
        self.stream.writeln(f"*{self.COLORS['header']}  ResGenie 单元测试运行 {self.COLORS['reset']}*")
        self.stream.writeln(f"{self.COLORS['bold']}{'*'*26}{self.COLORS['reset']}")
        self.stream.writeln()
    
    def stopTestRun(self):
        elapsed = time.time() - self.start_time
        
        self.stream.writeln()
        self.stream.writeln()
        self.stream.writeln(f"{self.COLORS['bold']}{'*'*26}{self.COLORS['reset']}")
        self.stream.writeln(f"*{self.COLORS['header']}    单元测试结果汇总    {self.COLORS['reset']}*")
        self.stream.writeln(f"{self.COLORS['bold']}{'*'*26}{self.COLORS['reset']}")
        self.stream.writeln()
        
        total = self.pass_count + self.fail_count + self.error_count + self.skip_count
        
        if self.fail_count == 0 and self.error_count == 0:
            status = f"{self.COLORS['pass']}✓ 全部通过{self.COLORS['reset']}"
        else:
            status = f"{self.COLORS['fail']}✗ 存在失败{self.COLORS['reset']}"
        
        result_parts = [f"总计: {total}", f"{self.COLORS['pass']}✓ 通过: {self.pass_count}{self.COLORS['reset']}"]
        if self.fail_count > 0:
            result_parts.append(f"{self.COLORS['fail']}✗ 失败: {self.fail_count}{self.COLORS['reset']}")
        if self.error_count > 0:
            result_parts.append(f"{self.COLORS['error']}⚠  错误: {self.error_count}{self.COLORS['reset']}")
        if self.skip_count > 0:
            result_parts.append(f"{self.COLORS['skip']}◯ 跳过: {self.skip_count}{self.COLORS['reset']}")
        
        self.stream.writeln("  " + "  │  ".join(result_parts))
        self.stream.writeln(f"  状态: {status}")
        self.stream.writeln(f"  耗时: {self.COLORS['cyan']}{elapsed:.3f}s{self.COLORS['reset']}")
        self.stream.writeln()
        
        if self.failures_detail or self.errors_detail:
            self.stream.writeln(f"{self.COLORS['bold']}{'*'*26}{self.COLORS['reset']}")
            self.stream.writeln(f"*{self.COLORS['fail']}      ✗  失败详情       {self.COLORS['reset']}*")
            self.stream.writeln(f"{self.COLORS['bold']}{'*'*26}{self.COLORS['reset']}")
            self.stream.writeln()
            
            for test, traceback in self.failures_detail:
                self.stream.writeln(f"{self.COLORS['fail']}  FAIL: {test}{self.COLORS['reset']}")
                self.stream.writeln(f"  {traceback}")
            
            for test, traceback in self.errors_detail:
                self.stream.writeln(f"{self.COLORS['error']}  ERROR: {test}{self.COLORS['reset']}")
                self.stream.writeln(f"  {traceback}")
    
    def startTest(self, test):
        super().startTest(test)
        self.test_count += 1
        if self._verbosity > 1:
            test_desc = str(test)
            self.stream.write(f"  {test_desc} ... ")
            self.stream.flush()
    
    def addSuccess(self, test):
        super().addSuccess(test)
        self.pass_count += 1
        if self._verbosity > 1:
            self.stream.writeln(f"{self.COLORS['pass']}✓{self.COLORS['reset']}")
        else:
            self.stream.write(f"{self.COLORS['pass']}✓{self.COLORS['reset']}")
            self.stream.flush()
    
    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.fail_count += 1
        self.failures_detail.append((test, self._exc_info_to_string(err, test)))
        if self._verbosity > 1:
            self.stream.writeln(f"{self.COLORS['fail']}✗ FAIL{self.COLORS['reset']}")
        else:
            self.stream.write(f"{self.COLORS['fail']}✗{self.COLORS['reset']}")
            self.stream.flush()
    
    def addError(self, test, err):
        super().addError(test, err)
        self.error_count += 1
        self.errors_detail.append((test, self._exc_info_to_string(err, test)))
        if self._verbosity > 1:
            self.stream.writeln(f"{self.COLORS['error']}⚠ ERROR{self.COLORS['reset']}")
        else:
            self.stream.write(f"{self.COLORS['error']}⚠{self.COLORS['reset']}")
            self.stream.flush()
    
    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.skip_count += 1
        if self._verbosity > 1:
            self.stream.writeln(f"{self.COLORS['skip']}◯ SKIP{self.COLORS['reset']}")
        else:
            self.stream.write(f"{self.COLORS['skip']}◯{self.COLORS['reset']}")
            self.stream.flush()

color = ColoredTextTestResult.COLORS

class ProgressTestRunner(unittest.TextTestRunner):
    """带进度显示的测试运行器"""
    
    resultclass = ColoredTextTestResult
    
    def __init__(self, stream=None, descriptions=True, verbosity=1,
                 failfast=False, buffer=False, resultclass=None,
                 warnings=None, *, tb_locals=False):
        super().__init__(stream, descriptions, verbosity, failfast, 
                        buffer, resultclass, warnings, tb_locals=tb_locals)
    
    def run(self, test):
        result = self._makeResult()
        unittest.signals.registerResult(result)
        result.failfast = self.failfast
        result.buffer = self.buffer
        result.tb_locals = self.tb_locals
        
        result.startTestRun()
        try:
            test(result)
        finally:
            result.stopTestRun()
        
        return result


def run_tests(test_dir="tests", pattern="test_*.py", verbosity=1):
    """运行测试"""
    if test_dir == "tests/integration":
        return run_integration_tests(test_dir, pattern, verbosity)
    elif test_dir == "tests":
        # 运行单元测试
        unit_result = run_unit_tests("tests/unit", pattern, verbosity)
        
        # 运行集成测试
        integration_result = run_integration_tests("tests/integration")
        
        # 汇总结果
        print(f"{color['bold']}{'*'*26}{color['reset']}")
        print(f"*{color['header']}      测试结果汇总      {color['reset']}*")
        print(f"{color['bold']}{'*'*26}{color['reset']}")
        print(f"单元测试: {'✓ 通过' if unit_result == 0 else '✗ 失败'}")
        print(f"集成测试: {'✓ 通过' if integration_result == 0 else '✗ 失败'}")
        print(f"整体状态: {'✓ 全部通过' if unit_result == 0 and integration_result == 0 else '✗ 存在失败'}")
        print(f"{color['bold']}{'*'*26}{color['reset']}\n")
        
        return 0 if unit_result == 0 and integration_result == 0 else 1
    else:
        return run_unit_tests(test_dir, pattern, verbosity)


def run_unit_tests(test_dir="tests/unit", pattern="test_*.py", verbosity=1):
    """运行单元测试"""
    loader = unittest.TestLoader()
    suite = loader.discover(test_dir, pattern=pattern)
    
    runner = ProgressTestRunner(verbosity=verbosity)
    result = runner.run(suite)
    
    return 0 if result.wasSuccessful() else 1


def run_integration_tests(test_dir="tests/integration"):
    """运行集成测试"""
    import subprocess
    import os

    print(f"{color['bold']}{'*'*26}{color['reset']}")
    print(f"*{color['header']}  ResGenie 集成测试运行 {color['reset']}*")
    print(f"{color['bold']}{'*'*26}{color['reset']}")

    test_files = []
    for root, dirs, files in os.walk(test_dir):
        for file in files:
            if file.endswith('.py') and file.startswith('test_'):
                test_files.append(os.path.join(root, file))
    
    if not test_files:
        print("没有找到集成测试文件")
        return 0
    
    # 确保 test_database_full.py 先运行（它会初始化数据库）
    test_files.sort(key=lambda x: 0 if 'test_database_full.py' in x else 1)
    
    total_return_code = 0
    
    for test_file in test_files:
        print(f"运行测试: {test_file}")
        
        # 直接运行测试文件
        result = subprocess.run(
            [sys.executable, test_file],
            capture_output=True,
            text=True
        )
        
        # 输出测试结果
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print("错误输出:")
            print(result.stderr)
        
        if result.returncode != 0:
            total_return_code = result.returncode
    
    print(f"{color['bold']}{'*'*26}{color['reset']}")
    print(f"*{color['header']}    集成测试结果汇总    {color['reset']}*")
    print(f"{color['bold']}{'*'*26}{color['reset']}")
    print(f"总计运行 {len(test_files)} 个测试文件")
    print(f"状态: {'✓ 全部通过' if total_return_code == 0 else '✗ 存在失败'}")
    print(f"{'*'*26}\n")
    
    return total_return_code


def main():
    parser = ArgumentParser(description="ResGenie 测试运行器")
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="显示详细输出"
    )
    parser.add_argument(
        "--unit",
        action="store_true",
        help="只运行单元测试"
    )
    parser.add_argument(
        "--integration",
        action="store_true",
        help="只运行集成测试"
    )
    
    args = parser.parse_args()
    verbosity = 2 if args.verbose else 1
    
    if args.unit:
        return run_tests("tests/unit", verbosity=verbosity)
    elif args.integration:
        return run_tests("tests/integration", verbosity=verbosity)
    else:
        return run_tests("tests", verbosity=verbosity)


if __name__ == "__main__":
    sys.exit(main())
