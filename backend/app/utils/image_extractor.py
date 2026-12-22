import os
import shutil

import pymupdf

from app.core.logger_handler import logger
from app.utils.path_tool import get_abstract_path, get_data_path

# 存储结构：data/extracted_images/{user_id}/{md5}/
# 这样组织的好处：
# 1. 按用户隔离——不同用户之间的图片互不可见
# 2. 按文档 MD5 隔离——删除文档时可以直接删除整个 md5 目录
# 3. 路径中包含用户ID，便于图片鉴权时验证权限


def get_image_storage_dir(user_id:str,md5:str):
    """获取图片存储目录 data/extracted_images/{user_id}/{md5}/"""
    base_dir = os.path.join(get_data_path(),"extracted_images")
    storage_dir = os.path.join(base_dir,user_id, md5)
    if not os.path.exists(storage_dir):
        os.makedirs(storage_dir)
    return storage_dir


def _has_vector_graphics(page) -> bool:
    """判断页面是否包含值得交给视觉模型理解的矢量图/图表。"""
    try:
        drawings = page.get_drawings()
    except Exception:
        return False
    if not drawings:
        return False

    page_area = max(page.rect.width * page.rect.height, 1)
    substantial_shapes = 0
    for drawing in drawings:
        rect = drawing.get("rect")
        if rect and rect.width * rect.height >= page_area * 0.01:
            substantial_shapes += 1
    return len(drawings) >= 8 or substantial_shapes > 0


def extract_images_from_pdf(pdf_path:str,user_id:str,md5:str):
    """
    从PDF中提取所有嵌入的原始图片，保存到 data/extracted_images/{user_id}/{md5}/

    使用 PyMuPDF的 extract_image 方法提取每个图片对象的原始字节流，
    而不是进行屏幕截图/栅格化，因此可以保持图片的原始分辨率。

    图片命名规则：p{page_num}_i{img_idx}.{ext}
    - page_num: 页码（从0开始）
    - img_idx: 该页中的图片序号
    - ext: 原始格式（png/jpg/tiff 等）

    Args:
        pdf_path: PDF文件的绝对路径
        user_id: 用户ID
        md5: 文件的MD5值

    Returns:
        {page_num: [相对图片文件名列表]}
    """
    abs_path = get_abstract_path(pdf_path) if not os.path.isabs(pdf_path) else pdf_path
    if not os.path.exists(abs_path):
        logger.error(f"PDF文件不存在: {abs_path}")
        return {}

    output_dir = get_image_storage_dir(user_id,md5)
    result = {}

    try:
        doc = pymupdf.open(abs_path)
    except Exception as err:
        logger.error(f"打开PDF文件失败: {err}")
        return {}

    for page_num in range(len(doc)):
        page = doc[page_num]
        # get_images(full=True) 返回该页所有图片引用列表（包括嵌套在 Form XObject 中的图片）
        img_list = page.get_images(full=True)
        page_images = []

        for img_idx, img in enumerate(img_list):
            # PyMuPDF 的 get_images(full=True) 返回元组，img[0] 即 xref 整数
            xref = img[0]
            try:
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                ext = base_image["ext"]
                file_name = f"p{page_num}_i{img_idx}.{ext}"
                filepath = os.path.join(output_dir, file_name)

                with open(filepath, "wb") as f:
                    f.write(image_bytes)

                page_images.append(file_name)
            except Exception as err:
                logger.error(f"提取图片失败: {err}")
                continue
        # 图表、流程图和部分表格由矢量路径绘制，page.get_images() 无法提取。
        # 对此类页面保存整页预览，既让前端能看到视觉内容，也触发云端视觉理解。
        if not page_images and _has_vector_graphics(page):
            try:
                page_file_name = f"p{page_num}_page.png"
                page_pixmap = page.get_pixmap(matrix=pymupdf.Matrix(1, 1), alpha=False)
                page_pixmap.save(os.path.join(output_dir, page_file_name))
                page_images.append(page_file_name)
            except Exception as err:
                logger.error(f"渲染矢量图页面失败: {err}")
        result[page_num] = page_images

    doc.close()
    total_images = sum(len(v) for v in result.values())
    logger.info(f"成功提取 {total_images} 个视觉素材到 {output_dir}")
    return result

def delete_image_directory(user_id: str, md5: str) -> bool:
    """
    删除指定用户和md5的图片目录。
    当用户删除某个文档时，同步清理对应的图片目录，避免残留文件占用磁盘。
    """
    base_dir = os.path.join(get_data_path(), 'extracted_images')
    storage_dir = os.path.join(base_dir, user_id, md5)
    if os.path.exists(storage_dir):
        shutil.rmtree(storage_dir)
        logger.info(f"【图片清理】已删除图片目录: {storage_dir}")
        return True
    return False


def delete_user_all_images(user_id: str) -> bool:
    """
    删除指定用户的所有图片目录。
    当用户清空整个知识库时调用，清理该用户的所有提取图片。
    """
    base_dir = os.path.join(get_data_path(), 'extracted_images')
    user_dir = os.path.join(base_dir, user_id)
    if os.path.exists(user_dir):
        shutil.rmtree(user_dir)
        logger.info(f"【图片清理】已删除用户 {user_id} 的所有图片")
        return True
    return False
