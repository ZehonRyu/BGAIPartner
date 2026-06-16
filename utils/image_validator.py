"""
图片校验工具模块
"""
from io import BytesIO
from PIL import Image
from config import MAX_IMAGE_SIZE, ALLOWED_IMAGE_EXTENSIONS, IMAGE_WIDTH_LIMIT, IMAGE_HEIGHT_LIMIT

class ImageValidator:
    @staticmethod
    def validate_size(image_bytes: bytes) -> bool:
        """
        校验图片大小
        """
        if len(image_bytes) > MAX_IMAGE_SIZE:
            return False
        return True
    
    @staticmethod
    def validate_extension(filename: str) -> bool:
        """
        校验图片扩展名
        """
        if not filename:
            return False
        ext = filename.split(".")[-1].lower()
        return ext in ALLOWED_IMAGE_EXTENSIONS
    
    @staticmethod
    def validate_dimensions(image_bytes: bytes) -> bool:
        """
        校验图片尺寸
        """
        try:
            image = Image.open(BytesIO(image_bytes))
            width, height = image.size
            if width > IMAGE_WIDTH_LIMIT or height > IMAGE_HEIGHT_LIMIT:
                return False
            return True
        except Exception:
            return False
    
    @staticmethod
    def validate_image(image_bytes: bytes, filename: str) -> tuple[bool, str]:
        """
        综合校验图片
        返回 (是否通过, 错误信息)
        """
        # 校验扩展名
        if not ImageValidator.validate_extension(filename):
            return False, f"不支持的图片格式，支持格式: {', '.join(ALLOWED_IMAGE_EXTENSIONS)}"
        
        # 校验大小
        if not ImageValidator.validate_size(image_bytes):
            return False, f"图片大小超过限制，最大 {MAX_IMAGE_SIZE / (1024 * 1024):.1f}MB"
        
        # 校验尺寸
        if not ImageValidator.validate_dimensions(image_bytes):
            return False, f"图片尺寸超过限制，最大 {IMAGE_WIDTH_LIMIT}x{IMAGE_HEIGHT_LIMIT}"
        
        return True, "校验通过"
    
    @staticmethod
    def get_image_info(image_bytes: bytes) -> dict:
        """
        获取图片信息
        """
        try:
            image = Image.open(BytesIO(image_bytes))
            return {
                "width": image.width,
                "height": image.height,
                "format": image.format,
                "size_bytes": len(image_bytes)
            }
        except Exception as e:
            return {"error": str(e)}