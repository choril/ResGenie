"""ResGenie 工作流引擎模块

该模块基于 LangGraph 实现了工作流引擎框架，提供：
- 工作流节点定义和管理
- 节点间连接关系管理
- 条件分支逻辑处理
- 工作流状态管理
- 异常处理流程
- 循环检测与控制机制
- 执行状态跟踪与反馈

工作流引擎是智能体协同工作的核心，负责编排多个智能体（Planner/Researcher/Analyzer/Writer）的执行流程。
"""
import time
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, TypedDict, Union

from langgraph.graph import StateGraph, END
from langgraph.pregel import Pregel

from .logging import get_logger

logger = get_logger(__name__)

DEFAULT_MAX_ITERATIONS = 10
DEFAULT_MAX_NODE_VISITS = 100
DEFAULT_MAX_TOTAL_STEPS = 1000

class WorkflowStatus(str, Enum):
    """工作流运行状态枚举
    
    定义了工作流在不同场景下的运行状态，用于状态管理和监控。
    
    Attributes:
        IDLE: 工作流空闲状态，等待启动
        RUNNING: 工作流正在执行
        PAUSED: 工作流暂停执行
        COMPLETED: 工作流成功完成
        FAILED: 工作流执行失败
        MAX_ITERATIONS_EXCEEDED: 超过最大迭代次数
        INFINITE_LOOP_DETECTED: 检测到无限循环
    """
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    MAX_ITERATIONS_EXCEEDED = "max_iterations_exceeded"
    INFINITE_LOOP_DETECTED = "infinite_loop_detected"

class LoopDetectionStrategy(str, Enum):
    """循环检测策略枚举
    
    Attributes:
        NODE_VISIT_COUNT: 基于节点访问次数检测
        PATH_HISTORY: 基于路径历史检测
        ITERATION_COUNT: 基于迭代次数检测
        COMBINED: 综合检测策略
    """
    NODE_VISIT_COUNT = "node_visit_count"
    PATH_HISTORY = "path_history"
    ITERATION_COUNT = "iteration_count"
    COMBINED = "combined"

class WorkflowState(TypedDict, total=False):
    """工作流状态定义
    
    该状态类用于在工作流执行过程中传递和跟踪全局状态。
    所有字段都是可选的（total=False），以支持增量更新。
    
    Attributes:
        workflow_id: 工作流实例ID
        workflow_name: 工作流名称
        status: 工作流当前运行状态
        current_node: 当前执行的节点名称
        agent_states: 各个智能体的状态
        context: 全局上下文信息
        error: 错误信息
        metadata: 元数据，存储额外信息
        step_count: 执行步骤计数
        start_time: 开始时间戳
        end_time: 结束时间戳
        node_visit_history: 节点访问历史记录
        loop_iteration_count: 循环迭代次数
        loop_detected: 是否检测到循环
        execution_path: 执行路径记录
    """
    workflow_id: str
    workflow_name: str
    status: WorkflowStatus
    current_node: str
    agent_states: Dict[str, Any]
    context: Dict[str, Any]
    error: str
    metadata: Dict[str, Any]
    step_count: int
    start_time: float
    end_time: float
    node_visit_history: Dict[str, int]
    loop_iteration_count: int
    loop_detected: bool
    execution_path: List[str]

class WorkflowError(Exception):
    """工作流异常基类
    
    所有工作流相关的异常都应继承此类，便于统一异常处理。
    
    Attributes:
        workflow_name: 发生异常的工作流名称
        message: 错误消息
        original_error: 原始异常（如果有）
    """
    
    def __init__(
        self,
        message: str,
        workflow_name: Optional[str] = None,
        original_error: Optional[Exception] = None
    ):
        self.workflow_name = workflow_name
        self.message = message
        self.original_error = original_error
        logger.error(self._format_message())     
        super().__init__(self._format_message())

    def _format_message(self) -> str:
        parts = []
        if self.workflow_name:
            parts.append(f"[{self.workflow_name}]")
        parts.append(self.message)
        if self.original_error:
            parts.append(f"原因: {str(self.original_error)}")
        return " | ".join(parts)

class NodeNotFoundError(WorkflowError):
    """节点未找到异常"""
    pass

class ConnectionError(WorkflowError):
    """连接错误异常"""
    pass

class WorkflowExecutionError(WorkflowError):
    """工作流执行异常"""
    pass

class LoopDetectedError(WorkflowError):
    """循环检测异常"""
    pass

class MaxIterationsExceededError(WorkflowError):
    """超过最大迭代次数异常"""
    pass

class WorkflowNode(ABC):
    """工作流节点抽象基类
    
    所有工作流节点都应继承此类。
    节点是工作流的基本执行单元，代表一个具体的操作或任务。
    
    Attributes:
        name: 节点名称（抽象属性，子类必须实现）
        description: 节点功能描述（抽象属性，子类必须实现）
        input_schema: 输入数据模式（可选）
        output_schema: 输出数据模式（可选）
    """
    
    @property
    @abstractmethod
    def name(self) -> str:
        """节点名称（子类必须实现）"""
        pass
    
    @property
    @abstractmethod
    def description(self) -> str:
        """节点功能描述（子类必须实现）"""
        pass
    
    @property
    def input_schema(self) -> Optional[Dict[str, Any]]:
        """输入数据模式（可选）"""
        return None
    
    @property
    def output_schema(self) -> Optional[Dict[str, Any]]:
        """输出数据模式（可选）"""
        return None
    
    async def run(self, state: WorkflowState) -> WorkflowState:
        """执行节点逻辑
        
        子类可以重写此方法以实现具体的节点逻辑。
        
        Args:
            state: 当前工作流状态
        
        Returns:
            更新后的工作流状态
        """
        logger.info(f"执行节点: {self.name}")
        state["current_node"] = self.name
        state["step_count"] = state.get("step_count", 0) + 1
        
        # 记录节点访问次数
        if "node_visit_history" not in state:
            state["node_visit_history"] = {}
        state["node_visit_history"][self.name] = state["node_visit_history"].get(self.name, 0) + 1
        
        # 记录执行路径
        if "execution_path" not in state:
            state["execution_path"] = []
        state["execution_path"].append(self.name)
        
        return state
    
    def validate_input(self, state: WorkflowState) -> bool:
        """验证输入数据
        
        Args:
            state: 当前工作流状态
        
        Returns:
            bool: 输入是否有效
        """
        return True
    
    def validate_output(self, state: WorkflowState) -> bool:
        """验证输出数据
        
        Args:
            state: 当前工作流状态
        
        Returns:
            bool: 输出是否有效
        """
        return True

class ConditionalEdge:
    """条件边类
    
    用于定义带有条件的节点连接，支持条件分支逻辑。
    
    Attributes:
        target_node: 目标节点名称
        condition: 条件函数，返回布尔值
        description: 条件描述
        priority: 优先级（数值越小优先级越高）
    """
    
    def __init__(
        self,
        target_node: str,
        condition: Callable[[WorkflowState], bool],
        description: Optional[str] = None,
        priority: int = 0
    ):
        """初始化条件边
        
        Args:
            target_node: 目标节点名称
            condition: 条件函数，接收工作流状态并返回布尔值
            description: 条件描述
            priority: 优先级（数值越小优先级越高）
        """
        self.target_node = target_node
        self.condition = condition
        self.description = description
        self.priority = priority

class LoopControlConfig:
    """循环控制配置类
    
    用于配置循环检测和控制参数。
    
    Attributes:
        max_iterations: 最大迭代次数
        max_node_visits: 单个节点最大访问次数
        max_total_steps: 最大总步骤数
        detection_strategy: 循环检测策略
        enable_loop_detection: 是否启用循环检测
        break_on_loop: 检测到循环时是否中断
    """
    
    def __init__(
        self,
        max_iterations: int = DEFAULT_MAX_ITERATIONS,
        max_node_visits: int = DEFAULT_MAX_NODE_VISITS,
        max_total_steps: int = DEFAULT_MAX_TOTAL_STEPS,
        detection_strategy: LoopDetectionStrategy = LoopDetectionStrategy.COMBINED,
        enable_loop_detection: bool = True,
        break_on_loop: bool = True
    ):
        self.max_iterations = max_iterations
        self.max_node_visits = max_node_visits
        self.max_total_steps = max_total_steps
        self.detection_strategy = detection_strategy
        self.enable_loop_detection = enable_loop_detection
        self.break_on_loop = break_on_loop
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "max_iterations": self.max_iterations,
            "max_node_visits": self.max_node_visits,
            "max_total_steps": self.max_total_steps,
            "detection_strategy": self.detection_strategy.value,
            "enable_loop_detection": self.enable_loop_detection,
            "break_on_loop": self.break_on_loop
        }

class LoopDetector:
    """循环检测器类
    
    提供多种循环检测策略，用于检测工作流执行过程中的循环。
    """
    
    @staticmethod
    def detect_by_node_visit_count(
        state: WorkflowState,
        max_visits: int
    ) -> bool:
        """基于节点访问次数检测循环
        
        Args:
            state: 工作流状态
            max_visits: 最大访问次数
        
        Returns:
            bool: 是否检测到循环
        """
        visit_history = state.get("node_visit_history", {})
        for node_name, visit_count in visit_history.items():
            if visit_count > max_visits:
                logger.warning(f"[{state['workflow_name']}] 节点 {node_name} 访问次数超过限制: {visit_count} > {max_visits}")
                return True
        return False
    
    @staticmethod
    def detect_by_path_history(
        state: WorkflowState,
        pattern_length: int = 3
    ) -> bool:
        """基于路径历史检测循环
        
        检测执行路径中是否存在重复的模式。
        
        Args:
            state: 工作流状态
            pattern_length: 检测的循环模式长度
        
        Returns:
            bool: 是否检测到循环
        """
        execution_path = state.get("execution_path", [])
        if len(execution_path) < pattern_length * 2:
            return False
        
        for i in range(len(execution_path) - pattern_length * 2 + 1):
            pattern = execution_path[i:i + pattern_length]
            next_pattern = execution_path[i + pattern_length:i + pattern_length * 2]
            if pattern == next_pattern:
                logger.warning(f"[{state['workflow_name']}] 检测到重复执行模式: {' -> '.join(pattern)}")
                return True
        return False
    
    @staticmethod
    def detect_by_iteration_count(
        state: WorkflowState,
        max_iterations: int
    ) -> bool:
        """基于迭代次数检测循环
        
        Args:
            state: 工作流状态
            max_iterations: 最大迭代次数
        
        Returns:
            bool: 是否超过最大迭代次数
        """
        iteration_count = state.get("loop_iteration_count", 0)
        if iteration_count > max_iterations:
            logger.warning(f"[{state['workflow_name']}] 迭代次数超过限制: {iteration_count} > {max_iterations}")
            return True
        return False
    
    @staticmethod
    def combined_detection(
        state: WorkflowState,
        config: LoopControlConfig
    ) -> tuple[bool, Optional[str]]:
        """综合循环检测
        
        结合多种检测策略进行循环检测。
        
        Args:
            state: 工作流状态
            config: 循环控制配置
        
        Returns:
            tuple[bool, Optional[str]]: (是否检测到循环, 检测原因)
        """
        if config.detection_strategy == LoopDetectionStrategy.NODE_VISIT_COUNT:
            if LoopDetector.detect_by_node_visit_count(state, config.max_node_visits):
                return True, "节点访问次数超过限制"
        
        elif config.detection_strategy == LoopDetectionStrategy.PATH_HISTORY:
            if LoopDetector.detect_by_path_history(state):
                return True, "检测到重复执行模式"
        
        elif config.detection_strategy == LoopDetectionStrategy.ITERATION_COUNT:
            if LoopDetector.detect_by_iteration_count(state, config.max_iterations):
                return True, "迭代次数超过限制"
        
        elif config.detection_strategy == LoopDetectionStrategy.COMBINED:
            if LoopDetector.detect_by_node_visit_count(state, config.max_node_visits):
                return True, "节点访问次数超过限制"
            
            if LoopDetector.detect_by_path_history(state):
                return True, "检测到重复执行模式"
            
            if LoopDetector.detect_by_iteration_count(state, config.max_iterations):
                return True, "迭代次数超过限制"
            
            step_count = state.get("step_count", 0)
            if step_count > config.max_total_steps:
                return True, f"总步骤数超过限制: {step_count} > {config.max_total_steps}"
        
        return False, None

class Workflow:
    """工作流类
    
    代表一个完整的工作流定义，包含节点和它们之间的连接关系。
    支持循环检测、状态跟踪和错误处理。
    
    Attributes:
        name: 工作流名称
        description: 工作流描述
        nodes: 节点字典
        edges: 边字典
        start_node: 起始节点名称
        graph: LangGraph 状态图实例
        loop_config: 循环控制配置
    """
    
    def __init__(
        self,
        name: str,
        description: str,
        start_node: Optional[str] = None,
        loop_config: Optional[LoopControlConfig] = None
    ):
        """初始化工作流
        
        Args:
            name: 工作流名称
            description: 工作流描述
            start_node: 起始节点名称
            loop_config: 循环控制配置
        """
        self.name = name
        self.description = description
        self.nodes: Dict[str, WorkflowNode] = {}
        self.edges: Dict[str, Union[str, List[ConditionalEdge]]] = {}
        self.start_node = start_node
        self.graph: Optional[StateGraph] = None
        self.compiled_graph: Optional[Pregel] = None
        self.loop_config = loop_config or LoopControlConfig()   
        self._static_loops: Set[str] = set()   # 静态循环检测
        self._last_state: Optional[WorkflowState] = None  # 存储最后执行的状态
        
        logger.info(f"[Workflow] 创建工作流: {name} - {description}")
    
    def add_node(self, node: WorkflowNode) -> "Workflow":
        """添加节点
        
        Args:
            node: 工作流节点实例
        
        Returns:
            Workflow: 工作流实例，支持链式调用
        """
        self.nodes[node.name] = node
        logger.info(f"[{self.name}] 添加节点: {node.name} - {node.description}")
        return self
    
    def add_edge(self, source: str, target: Union[str, List[ConditionalEdge]]) -> "Workflow":
        """添加边
        
        Args:
            source: 源节点名称
            target: 目标节点名称或条件边列表
        
        Returns:
            Workflow: 工作流实例，支持链式调用
        
        Raises:
            NodeNotFoundError: 如果源节点不存在
        """
        if source not in self.nodes:
            raise NodeNotFoundError(f"源节点不存在: {source}", self.name)
        
        if isinstance(target, str):
            if target != END and target not in self.nodes:
                raise NodeNotFoundError(f"目标节点不存在: {target}", self.name)
        else:
            for conditional_edge in target:
                if conditional_edge.target_node != END and conditional_edge.target_node not in self.nodes:
                    raise NodeNotFoundError(f"目标节点不存在: {conditional_edge.target_node}", self.name)
        
        self.edges[source] = target
        logger.info(f"[{self.name}] 添加边: {source} -> {target}")
        return self
    
    def set_start_node(self, node_name: str) -> "Workflow":
        """设置起始节点
        
        Args:
            node_name: 起始节点名称
        
        Returns:
            Workflow: 工作流实例，支持链式调用
        
        Raises:
            NodeNotFoundError: 如果节点不存在
        """
        if node_name not in self.nodes:
            raise NodeNotFoundError(f"节点不存在: {node_name}", self.name)
        
        self.start_node = node_name
        logger.info(f"[{self.name}] 设置起始节点: {node_name}")
        return self
    
    def detect_static_loops(self) -> List[str]:
        """检测静态循环依赖
        
        在编译时检测工作流中存在的循环结构。
        
        Returns:
            List[str]: 循环路径列表
        """
        loops = []   
        visited = set()   
        rec_stack = set()  # 递归栈，用于检测循环
        
        def dfs(node: str, path: List[str]):
            visited.add(node)
            rec_stack.add(node)
            path.append(node)
            
            if node in self.edges:
                target = self.edges[node]
                targets = [target] if isinstance(target, str) else [e.target_node for e in target]
                
                for next_node in targets:
                    if next_node == END:
                        continue
                    
                    if next_node not in visited:
                        dfs(next_node, path.copy())
                    elif next_node in rec_stack:
                        loop_start_idx = path.index(next_node)
                        loop_path = path[loop_start_idx:] + [next_node]
                        loop_str = " -> ".join(loop_path)
                        loops.append(loop_str)
                        self._static_loops.add(loop_str)
            
            rec_stack.remove(node)
        
        if self.start_node:
            dfs(self.start_node, [])
        
        if loops:
            logger.warning(f"[{self.name}] 检测到 {len(loops)} 个静态循环: {', '.join(loops)}")
        
        return loops
    
    def compile(self) -> "Workflow":
        """编译工作流
        
        创建 LangGraph 状态图并编译工作流。
        
        Returns:
            Workflow: 工作流实例，支持链式调用
        
        Raises:
            ValueError: 如果没有设置起始节点
        """
        if not self.start_node:
            raise ValueError(f"[{self.name}] 必须设置起始节点")
        
        self.detect_static_loops()
        
        self.graph = StateGraph(WorkflowState)
        
        # 动态循环检测
        for node_name, node in self.nodes.items():
            wrapped_node = self._wrap_node_with_loop_detection(node)
            self.graph.add_node(node_name, wrapped_node)
        
        for source, target in self.edges.items():
            if isinstance(target, str):
                self.graph.add_edge(source, target)
            else:
                if len(target) > 0:
                    sorted_edges = sorted(target, key=lambda e: e.priority)
                    branches = {}
                    for i, conditional_edge in enumerate(sorted_edges):
                        branch_name = f"branch_{i}"
                        branches[branch_name] = conditional_edge.target_node
                    branches["__no_match__"] = END

                    def conditional_function(state, edges=sorted_edges, source_node=source):
                        for i, edge in enumerate(edges):
                            if edge.condition(state):
                                return f"branch_{i}"
                        logger.warning(f"[{self.name}] 节点 {source_node} 的条件边无匹配，工作流默认结束")
                        return "__no_match__"

                    self.graph.add_conditional_edges(
                        source,
                        conditional_function,
                        branches
                    )
        
        self.graph.set_entry_point(self.start_node)
        
        self.compiled_graph = self.graph.compile()
        logger.info(f"[Workflow] 编译工作流: {self.name}")
        return self
    
    def _calculate_loop_iteration_count(self, state: WorkflowState) -> int:
        """根据节点访问历史计算循环重复次数"""
        visit_history = state.get("node_visit_history", {})
        if not visit_history:
            return 0
        return max(0, max(visit_history.values()) - 1)

    def _wrap_node_with_loop_detection(self, node: WorkflowNode) -> Callable:
        """包装节点以添加循环检测
        
        Args:
            node: 工作流节点
        
        Returns:
            Callable: 包装后的节点执行函数
        """
        async def wrapped_node(state: WorkflowState) -> WorkflowState:
            state = await node.run(state)
            state["loop_iteration_count"] = self._calculate_loop_iteration_count(state)

            # 保存最后执行的状态
            self._last_state = state.copy()

            if self.loop_config.enable_loop_detection:
                is_loop, reason = LoopDetector.combined_detection(state, self.loop_config)
                
                if is_loop:
                    state["loop_detected"] = True
                    state["status"] = WorkflowStatus.INFINITE_LOOP_DETECTED
                    state["error"] = f"循环检测: {reason}"
                    
                    # 保存包含循环检测信息的状态
                    self._last_state = state.copy()
                    
                    if self.loop_config.break_on_loop:
                        raise LoopDetectedError(
                            message=reason,
                            workflow_name=self.name
                        )
            
            return state
        
        return wrapped_node
    
    def _initialize_state(self, initial_state: Optional[WorkflowState] = None) -> WorkflowState:
        """初始化工作流状态
        
        Args:
            initial_state: 初始工作流状态
        
        Returns:
            WorkflowState: 完整的工作流状态
        """
        if initial_state is None:
            initial_state = WorkflowState()
        
        initial_state.setdefault("workflow_id", f"{self.name}_{int(time.time() * 1000)}")
        initial_state.setdefault("workflow_name", self.name)
        initial_state.setdefault("status", WorkflowStatus.RUNNING)
        initial_state.setdefault("current_node", self.start_node)
        initial_state.setdefault("agent_states", {})
        initial_state.setdefault("context", {})
        initial_state.setdefault("error", "")
        initial_state.setdefault("metadata", {})
        initial_state.setdefault("step_count", 0)
        if initial_state.get("start_time", 0) <= 0:
            initial_state["start_time"] = time.time()
        initial_state.setdefault("end_time", 0)
        initial_state.setdefault("node_visit_history", {})
        initial_state.setdefault("loop_iteration_count", 0)
        initial_state.setdefault("loop_detected", False)
        initial_state.setdefault("execution_path", [])
        
        if "max_iterations" not in initial_state.get("context", {}):
            initial_state["context"]["max_iterations"] = self.loop_config.max_iterations
        
        return initial_state
    
    def _handle_error(self, state: WorkflowState, status: WorkflowStatus, error_message: str) -> WorkflowState:
        """处理工作流错误
        
        Args:
            state: 初始工作流状态
            status: 错误状态
            error_message: 错误消息
        
        Returns:
            WorkflowState: 最终工作流状态
        """
        if self._last_state:
            final_state = self._last_state
            final_state["status"] = status
            final_state["error"] = error_message
            final_state["end_time"] = time.time()
            
            final_state["loop_iteration_count"] = self._calculate_loop_iteration_count(final_state)

            logger.info(f"[{self.name}] 执行统计: 步骤数={final_state.get('step_count')}, "
                       f"循环迭代次数={final_state.get('loop_iteration_count')}, "
                       f"节点访问历史={final_state.get('node_visit_history')}")
            return final_state
        else:
            state["status"] = status
            state["error"] = error_message
            state["end_time"] = time.time()
            state["loop_iteration_count"] = self._calculate_loop_iteration_count(state)
            return state
    
    async def run(self, initial_state: Optional[WorkflowState] = None) -> WorkflowState:
        """运行工作流
        
        Args:
            initial_state: 初始工作流状态
        
        Returns:
            WorkflowState: 最终工作流状态
        
        Raises:
            ValueError: 如果工作流未编译
        """
        if not self.compiled_graph:
            raise ValueError(f"[{self.name}] 工作流未编译，请先调用 compile() 方法")
        
        state = self._initialize_state(initial_state)
        
        logger.info(f"[{self.name}] 开始运行工作流")
        logger.info(f"[{self.name}] 循环控制配置: {self.loop_config.to_dict()}")
        
        try:
            self._last_state = None
            
            result = await self.compiled_graph.ainvoke(state)
            
            if result.get("loop_detected"):
                result["status"] = WorkflowStatus.INFINITE_LOOP_DETECTED
            else:
                result["status"] = WorkflowStatus.COMPLETED
            
            result["end_time"] = time.time()
            result["loop_iteration_count"] = self._calculate_loop_iteration_count(result)

            logger.info(f"[{self.name}] 工作流运行完成")
            logger.info(f"[{self.name}] 执行统计: 步骤数={result.get('step_count')}, "
                       f"循环迭代次数={result.get('loop_iteration_count')}, "
                       f"节点访问历史={result.get('node_visit_history')}")
            return result
            
        except LoopDetectedError as e:
            logger.error(f"[{self.name}] 检测到非预期循环，工作流中断", exc_info=e)
            return self._handle_error(state, WorkflowStatus.INFINITE_LOOP_DETECTED, str(e))
            
        except Exception as e:
            logger.error(f"[{self.name}] 工作流运行失败", exc_info=e)
            return self._handle_error(state, WorkflowStatus.FAILED, str(e))
    
    def get_nodes(self) -> List[WorkflowNode]:
        """获取所有节点
        
        Returns:
            List[WorkflowNode]: 节点列表
        """
        return list(self.nodes.values())
    
    def get_node(self, node_name: str) -> Optional[WorkflowNode]:
        """获取指定节点
        
        Args:
            node_name: 节点名称
        
        Returns:
            Optional[WorkflowNode]: 节点实例或 None
        """
        return self.nodes.get(node_name)
    
    def get_edges(self) -> Dict[str, Union[str, List[ConditionalEdge]]]:
        """获取所有边
        
        Returns:
            Dict[str, Union[str, List[ConditionalEdge]]]: 边字典
        """
        return self.edges
    
    def get_workflow_info(self) -> Dict[str, Any]:
        """获取工作流信息
        
        Returns:
            Dict[str, Any]: 工作流信息字典
        """
        return {
            "name": self.name,
            "description": self.description,
            "start_node": self.start_node,
            "node_count": len(self.nodes),
            "edge_count": len(self.edges),
            "compiled": self.compiled_graph is not None,
            "loop_config": self.loop_config.to_dict(),
            "static_loops": list(self._static_loops),
            "nodes": {name: node.description for name, node in self.nodes.items()}
        }
    
    def get_execution_summary(self, state: WorkflowState) -> Dict[str, Any]:
        """获取执行摘要
        
        Args:
            state: 工作流状态
        
        Returns:
            Dict[str, Any]: 执行摘要
        """
        start_time = state.get("start_time", 0)
        end_time = state.get("end_time", 0) or time.time()
        duration = end_time - start_time
        
        return {
            "workflow_name": self.name,
            "status": state.get("status", WorkflowStatus.IDLE).value,
            "step_count": state.get("step_count", 0),
            "loop_iteration_count": state.get("loop_iteration_count", 0),
            "duration_seconds": round(duration, 2),
            "node_visit_summary": state.get("node_visit_history", {}),
            "execution_path": state.get("execution_path", []),
            "loop_detected": state.get("loop_detected", False),
            "error": state.get("error", "")
        }

class WorkflowEngine:
    """工作流引擎类
    
    负责管理多个工作流实例，提供工作流的注册、执行和监控功能。
    
    Attributes:
        workflows: 工作流字典
    """
    
    def __init__(self):
        """初始化工作流引擎"""
        self.workflows: Dict[str, Workflow] = {}
        logger.info("[Workflow] 初始化工作流引擎")
    
    def register_workflow(self, workflow: Workflow) -> "WorkflowEngine":
        """注册工作流
        
        Args:
            workflow: 工作流实例
        
        Returns:
            WorkflowEngine: 工作流引擎实例，支持链式调用
        """
        self.workflows[workflow.name] = workflow
        logger.info(f"[Workflow] 注册工作流: {workflow.name}")
        return self
    
    def get_workflow(self, workflow_name: str) -> Optional[Workflow]:
        """获取工作流
        
        Args:
            workflow_name: 工作流名称
        
        Returns:
            Optional[Workflow]: 工作流实例或 None
        """
        return self.workflows.get(workflow_name)
    
    def get_workflows(self) -> List[Workflow]:
        """获取所有工作流
        
        Returns:
            List[Workflow]: 工作流列表
        """
        return list(self.workflows.values())
    
    async def run_workflow(self, workflow_name: str, initial_state: Optional[WorkflowState] = None) -> WorkflowState:
        """运行工作流
        
        Args:
            workflow_name: 工作流名称
            initial_state: 初始工作流状态
        
        Returns:
            WorkflowState: 最终工作流状态
        
        Raises:
            NodeNotFoundError: 如果工作流不存在
        """
        workflow = self.get_workflow(workflow_name)
        if not workflow:
            raise NodeNotFoundError(f"[Workflow] 工作流不存在: {workflow_name}")
        
        if not workflow.compiled_graph:
            workflow.compile()
        
        return await workflow.run(initial_state)
    
    def get_engine_info(self) -> Dict[str, Any]:
        """获取引擎信息
        
        Returns:
            Dict[str, Any]: 引擎信息字典
        """
        return {
            "workflow_count": len(self.workflows),
            "workflows": [wf.get_workflow_info() for wf in self.workflows.values()]
        }