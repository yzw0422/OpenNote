import asyncio
import json
import os
import threading
from datetime import datetime

from app.core.logger_handler import logger
from app.utils.config import document_config
from app.utils.path_tool import get_abstract_path


class MD5Store:
    """MD5存储管理器"""

    def __init__(self):
        self.base_dir = os.path.dirname(get_abstract_path(document_config['md5_hex_store']))
        self._lock = threading.Lock()

    def _get_md5_store_dir(self,user_id:str=None):
        """
        获取用户MD5存储目录

        :param user_id: 用户ID,为None时,返回公共MD5存储目录
        """
        if user_id:
            return os.path.join(self.base_dir,'user_md5',user_id)

        else:
            return os.path.join(self.base_dir,'public_md5')

    def _get_md5_path(self, user_id: str = None) -> str:
        return os.path.join(self._get_md5_store_dir(user_id), 'md5_hex_store.txt')

    @staticmethod
    def _read_records_from_path(md5_path: str) -> list[dict]:
        if not os.path.isfile(md5_path):
            return []

        records: list[dict] = []
        with open(md5_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                if line.startswith('{'):
                    try:
                        records.append(json.loads(line))
                    except json.JSONDecodeError:
                        records.append({
                            'md5': line,
                            'filename': None,
                            'original_filename': None,
                            'upload_time': None,
                        })
                else:
                    records.append({
                        'md5': line,
                        'filename': None,
                        'original_filename': None,
                        'upload_time': None,
                    })
        return records

    @staticmethod
    def _write_records_unlocked(md5_path: str, records: list[dict]) -> None:
        md5_dir = os.path.dirname(md5_path)
        if not records:
            if os.path.exists(md5_path):
                os.remove(md5_path)
            if os.path.isdir(md5_dir):
                try:
                    os.rmdir(md5_dir)
                except OSError:
                    pass
            return

        os.makedirs(md5_dir, exist_ok=True)
        temp_path = f"{md5_path}.tmp"
        with open(temp_path, 'w', encoding='utf-8') as f:
            for record in records:
                f.write(json.dumps(record, ensure_ascii=False) + '\n')
        os.replace(temp_path, md5_path)

    def _save_md5_hex_sync(
            self,
            md5_hex: str,
            filename: str = None,
            original_filename: str = None,
            user_id: str = None,
    ) -> None:
        md5_path = self._get_md5_path(user_id)
        os.makedirs(os.path.dirname(md5_path), exist_ok=True)
        data = {
            'md5': md5_hex,
            'filename': filename,
            'original_filename': original_filename,
            'upload_time': datetime.now().isoformat(),
        }
        with self._lock:
            records = self._read_records_from_path(md5_path)
            for index, record in enumerate(records):
                if record.get('md5') == md5_hex:
                    records[index] = data
                    break
            else:
                records.append(data)
            self._write_records_unlocked(md5_path, records)


    async def check_md5(self,md5_for_check:str,user_id:str = None):
        """
        异步检查MD5是否存在
        :param md5_for_check: MD5值
        :param user_id: 用户ID,为None时,检查公共MD5存储目录
        :return: 是否存在
        """
        def _check() -> bool:
            records = self._read_records_from_path(self._get_md5_path(user_id))
            return any(record.get('md5') == md5_for_check for record in records)

        try:
            return await asyncio.to_thread(_check)
        except Exception as e:
            logger.error(f"检查MD5值{md5_for_check}是否存在时出错:{e}")
            return False


    async def save_md5_hex(self,md5_hex,filename:str=None,original_filename:str=None,user_id:str=None):
        """
        异步保存MD5值
        :param md5_hex: MD5值
        :param filename: 文件名,为None时,使用original_filename
        :param original_filename: 原始文件名,为None时,使用md5_hex
        :param user_id: 用户ID,为None时,保存到公共MD5存储目录
        """
        await asyncio.to_thread(
            self._save_md5_hex_sync,
            md5_hex,
            filename,
            original_filename,
            user_id,
        )



    def save_md5_hex_sync(self,md5_hex,filename:str=None,original_filename:str=None,user_id:str=None):
        """
        同步保存MD5值
        :param md5_hex: MD5值
        :param filename: 文件名,为None时,使用original_filename
        :param original_filename: 原始文件名,为None时,使用md5_hex
        :param user_id: 用户ID,为None时,保存到公共MD5存储目录
        """
        self._save_md5_hex_sync(md5_hex, filename, original_filename, user_id)

    async def _read_md5_records(self,user_id:str=None)->tuple:
        md5_path = self._get_md5_path(user_id)
        records = await asyncio.to_thread(self._read_records_from_path, md5_path)
        return md5_path, records

    async def _write_user_md5(self,md5_path:str,records:list):
        """
        异步写用户MD5记录,空列表时自带清理文件及目录
        :param md5_path: MD5文件路径
        :param records: 记录列表
        :return:
        """

        def _write() -> None:
            with self._lock:
                self._write_records_unlocked(md5_path, records)

        await asyncio.to_thread(_write)

    async def delete_user_md5(self,user_id:str):
        """
        异步删除用户MD5记录
        :param user_id: 用户ID
        :return:
        """
        md5_path = self._get_md5_path(user_id)

        def _delete() -> None:
            with self._lock:
                self._write_records_unlocked(md5_path, [])

        await asyncio.to_thread(_delete)
        logger.info(f"用户{user_id}的MD5记录已删除")

    async def delete_by_filename(self,user_id:str,filename:str):
        """
        通过文件名删除MD5记录
        :param user_id: 用户ID
        :param filename: 文件名
        :return:
        """

        md5_path = self._get_md5_path(user_id)

        def _delete() -> str | None:
            with self._lock:
                records = self._read_records_from_path(md5_path)
                found_md5 = None
                remaining = []
                for record in records:
                    record_filename = record.get('filename') or record.get('original_filename')
                    if record_filename == filename:
                        found_md5 = record.get('md5') or found_md5
                    else:
                        remaining.append(record)
                if found_md5 is None:
                    return None
                self._write_records_unlocked(md5_path, remaining)
                return found_md5

        result = await asyncio.to_thread(_delete)
        if result:
            logger.info(f"用户{user_id}的文件{filename}的MD5记录已删除")
        return result

    async def delete_single_md5(self,user_id:str,md5_to_delete:str)->bool:
        """
        异步删除用户单个MD5记录
        :param user_id: 用户ID
        :param md5_to_delete: MD5值
        :return:
        """
        md5_path = self._get_md5_path(user_id)

        def _delete() -> bool:
            with self._lock:
                records = self._read_records_from_path(md5_path)
                remaining = [r for r in records if r.get('md5') != md5_to_delete]
                if len(remaining) == len(records):
                    return False
                self._write_records_unlocked(md5_path, remaining)
                return True

        deleted = await asyncio.to_thread(_delete)
        if deleted:
            logger.info(f"用户{user_id}的MD5值{md5_to_delete}已删除")
        return deleted

    async def get_md5_info(self,user_id:str,md5_value:str):
        """
        获取用户MD5记录信息
        :param user_id: 用户ID
        :param md5_value: MD5值
        :return:
        """
        _,records = await self._read_md5_records(user_id)
        for record in records:
            if record.get('md5') == md5_value:
                return record
        return None

    async def get_all_md5_records(self,user_id:str)->list:
        """
        获取用户所有MD5记录
        :param user_id: 用户ID
        :return:
        """
        _,records = await self._read_md5_records(user_id)
        return records
