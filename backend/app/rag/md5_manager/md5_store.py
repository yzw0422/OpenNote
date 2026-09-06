import json
import os
from datetime import datetime

import aiofiles
from aiofiles import os as aio_os

from app.core.logger_handler import logger
from app.utils.config import document_config
from app.utils.path_tool import get_abstract_path


class MD5Store:
    """MD5存储管理器"""

    def __init__(self):
        self.base_dir = os.path.dirname(get_abstract_path(document_config['md5_hex_store']))

    def _get_md5_store_dir(self,user_id:str=None):
        """
        获取用户MD5存储目录

        :param user_id: 用户ID,为None时,返回公共MD5存储目录
        """
        if user_id:
            return os.path.join(self.base_dir,'user_md5',user_id)

        else:
            return os.path.join(self.base_dir,'public_md5')


    async def check_md5(self,md5_for_check:str,user_id:str = None):
        """
        异步检查MD5是否存在
        :param md5_for_check: MD5值
        :param user_id: 用户ID,为None时,检查公共MD5存储目录
        :return: 是否存在
        """
        md5_dir = self._get_md5_store_dir(user_id)
        md5_path = os.path.join(md5_dir,'md5_hex_store.txt')
        records = []
        if not await aio_os.path.exists(md5_dir):
            await aio_os.makedirs(md5_dir,exist_ok=True)
            async with aiofiles.open(md5_path,'w',encoding='utf-8') as f:
                pass
            return False

        if not await aio_os.path.exists(md5_path):
            async with aiofiles.open(md5_path,'w',encoding='utf-8') as f:
                pass
            return False

        try:
            async with aiofiles.open(md5_path,'r',encoding='utf-8') as f:
                async for line in f:
                    line = line.strip()
                    if not line:
                        continue

                    if line.startswith('{'):
                        try:
                            data = json.loads(line)
                            if data.get('md5') == md5_for_check:
                                return True
                        except Exception as e:
                            if line == md5_for_check:
                                return True
                    else:
                        if line == md5_for_check:
                            return True

            return False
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
        md5_dir = self._get_md5_store_dir(user_id)
        md5_path = os.path.join(md5_dir,'md5_hex_store.txt')

        if not await aio_os.path.exists(md5_dir):
            await aio_os.makedirs(md5_dir,exist_ok=True)

        data ={
            'md5':md5_hex,
            'filename':filename,
            'original_filename':original_filename,
            "upload_time":datetime.now().isoformat(),
        }
        async with aiofiles.open(md5_path,'w',encoding='utf-8') as f:
            await f.write(json.dumps(data,ensure_ascii=False)+'\n')



    def save_md5_hex_sync(self,md5_hex,filename:str=None,original_filename:str=None,user_id:str=None):
        """
        同步保存MD5值
        :param md5_hex: MD5值
        :param filename: 文件名,为None时,使用original_filename
        :param original_filename: 原始文件名,为None时,使用md5_hex
        :param user_id: 用户ID,为None时,保存到公共MD5存储目录
        """
        md5_dir = self._get_md5_store_dir(user_id)
        md5_path = os.path.join(md5_dir,'md5_hex_store.txt')

        if not os.path.exists(md5_dir):
            os.makedirs(md5_dir)

        data ={
            'md5':md5_hex,
            'filename':filename,
            'original_filename':original_filename,
            "upload_time":datetime.now().isoformat(),
        }
        with open(md5_path,'w',encoding='utf-8') as f:
            f.write(json.dumps(data,ensure_ascii=False)+'\n')

    async def _read_md5_records(self,user_id:str=None)->tuple:

        md5_dir = self._get_md5_store_dir(user_id)
        md5_path = os.path.join(md5_dir,'md5_hex_store.txt')

        if not await aio_os.path.exists(md5_dir):
            return md5_path,[]

        records = []
        async with aiofiles.open(md5_path,'r',encoding='utf-8') as f:
            async for line in f:
                line = line.strip()
                if not line:
                    continue

                if line.startswith('{'):
                    try:
                        data = json.loads(line)
                        records.append(data)
                    except Exception as e:
                        records.append({
                            'md5':line,
                            'filename':None,
                            'original_filename':None,
                            "upload_time":None


                        })
                else:
                    records.append({
                        'md5':line,
                        'filename':None,
                        'original_filename':None,
                        "upload_time":None

                    })


        return md5_path,records

    async def _write_user_md5(self,md5_path:str,records:list):
        """
        异步写用户MD5记录,空列表时自带清理文件及目录
        :param md5_path: MD5文件路径
        :param records: 记录列表
        :return:
        """

        if not records:
            md5_dir = os.path.dirname(md5_path)
            if await aio_os.path.exists(md5_path):
                await aio_os.remove(md5_dir)
            if await aio_os.path.exists(md5_dir):
                try:
                    await aio_os.rmdir(md5_dir)
                except Exception as e:
                    pass
            return

        async with aiofiles.open(md5_path,'w',encoding='utf-8') as f:
            for record in records:
                await f.write(json.dumps(record,ensure_ascii=False)+'\n')

    async def delete_user_md5(self,user_id:str):
        """
        异步删除用户MD5记录
        :param user_id: 用户ID
        :return:
        """
        md5_dir = get_abstract_path(user_id)
        md5_path = os.path.join(md5_dir,'md5_hex_store.txt')

        if not await aio_os.path.exists(md5_path):
            await aio_os.remove(md5_path)

        if await aio_os.path.exists(md5_dir):
            try:
                await aio_os.rmdir(md5_dir)
            except Exception as e:
                pass

        logger.info(f"用户{user_id}的MD5记录已删除")

    async def delete_by_filename(self,user_id:str,filename:str):
        """
        通过文件名删除MD5记录
        :param user_id: 用户ID
        :param filename: 文件名
        :return:
        """

        md5_path,records = await self._read_md5_records(user_id)
        if not records:
            return

        found_md5 = False
        remaining = []

        for record in records:
            record_filename = record.get('filename',record.get('original_filename'))
            if record_filename and record_filename == filename:
                found_md5 = record.get('md5')
            else:
                remaining.append(record)
        if found_md5 is None:
            return None

        await self._write_user_md5(md5_path,remaining)
        logger.info(f"用户{user_id}的文件{filename}的MD5记录已删除")
        return found_md5

    async def delete_single_md5(self,user_id:str,md5_to_delete:str)->bool:
        """
        异步删除用户单个MD5记录
        :param user_id: 用户ID
        :param md5_to_delete: MD5值
        :return:
        """
        md5_path,records = await self._read_md5_records(user_id)
        if not records:
            return False

        remaining = [r for r in records if r.get('md5') != md5_to_delete]
        if len(remaining) == len(records):
            return False

        await self._write_user_md5(md5_path,remaining)
        logger.info(f"用户{user_id}的MD5值{md5_to_delete}已删除")
        return True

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
