import queue
import threading
from typing import Any



class TaskQueue:
    """
    线程安全的任务队列管理器
    
    用于协调多线程切片和单线程写入之间的数据传送
    """
    
    def __init__(self,maxsize:int=100):
        """
        初始化任务队列

        Args:
            maxsize ： 队列的最大长度，超过时put会阻塞
        """
        self._task_queue = queue.Queue(maxsize=maxsize)
        self._completed_count = 0
        self._total_count = 0
        self._lock = threading.Lock()
        self._finished = False
        
        
    def set_total_count(self, count:int):
        """
        设置总任务数

        Args:
            count: 总任务数
        """
        with self._lock:
            self._total_count = count
            
            
    def put(self,item:Any,block:bool=True,timeout:float|None=None):
        """
        将任务放入队列

        Args:
            item: 任务项
            block: 是否阻塞，默认True
            timeout: 阻塞超时时间，默认None（无限等待）
        """
        self._task_queue.put(item,block=block,timeout=timeout)
        
        
    def get(self,block:bool=True,timeout:float|None=None)->Any:
        """
        从队列中获取任务

        Args:
            block: 是否阻塞，默认True
            timeout: 阻塞超时时间，默认None（无限等待）

        Returns:
            任务项
        """
        return self._task_queue.get(block=block,timeout=timeout)
    
    def task_done(self):
        """
        标记任务完成，并更新完成计数
        """
        with self._lock:
            self._completed_count += 1
            if self._completed_count >= self._total_count:
                self._finished = True
                
    def get_completed_count(self)->int:
        """
        获取已完成任务数

        Returns:
            已完成任务数
        """
        with self._lock:
            return self._completed_count
        
    def get_total_count(self)->int:
        """
        获取总任务数

        Returns:
            总任务数
        """
        with self._lock:
            return self._total_count
        
    def is_finished(self)->bool:
        """
        检查是否所有任务已完成

        Returns:
            True 如果所有任务已完成，否则 False
        """
        with self._lock:
            return self._finished and self._completed_count >= self._total_count
    
    def set_finished(self,finished:bool):
        """
        设置任务完成状态

        Args:
            finished: 任务完成状态
        """
        with self._lock:
            self._finished = finished
            
    def join(self):
        """
        阻塞直到所有任务完成
        """
        self._task_queue.join()
        
    def qsize(self)->int:
        """
        获取队列当前大小

        Returns:
            队列当前大小
        """
        return self._task_queue.qsize()
    
    def empty(self)->bool:
        """
        检查队列是否为空

        Returns:
            True 如果队列为空，否则 False
        """
        return self._task_queue.empty()
    
    def full(self)->bool:
        """
        检查队列是否已满

        Returns:
            True 如果队列已满，否则 False
        """
        return self._task_queue.full()
