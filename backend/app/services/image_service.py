import os
import logging
import httpx
import base64
from typing import Optional, Dict, Any, Tuple
from pathlib import Path
from backend.config import settings
from urllib.parse import urlparse, urljoin
import mimetypes
import re

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ImageService:
    """图片生成服务 - 支持多种图片生成API"""
    
    def __init__(self, output_dir: str = "static/images/scenes"):
        """初始化图片生成服务
        
        Args:
            output_dir: 图片输出目录
        """
        # 使用绝对路径，确保 Docker 和本地环境路径一致
        from backend.app.utils.paths import get_static_dir
        static_dir = get_static_dir()
        # 如果传入的是相对路径，转换为绝对路径
        if output_dir.startswith("static/"):
            self.output_dir = static_dir / output_dir.replace("static/", "")
        else:
            self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    async def generate_image(
        self,
        prompt: str,
        model_type: str,
        scene_id: int,
        frame_type: str = "start",  # "start" or "end"
        **kwargs
    ) -> Optional[str]:
        """生成图片
        
        Args:
            prompt: 图片生成提示词
            model_type: 模型类型 (flux, midjourney, kling, jimo)
            scene_id: 场景ID
            frame_type: 帧类型 ("start" or "end")
            **kwargs: 其他参数
            
        Returns:
            生成的图片URL，失败返回None
        """
        try:
            res = await self.generate_image_with_source(prompt, model_type, scene_id, frame_type, **kwargs)
            return res[0] if res else None
        except Exception as e:
            logger.error(f"生成图片失败: {e}", exc_info=True)
            return None
    
    async def generate_image_with_source(
        self,
        prompt: str,
        model_type: str,
        scene_id: int,
        frame_type: str = "start",
        **kwargs
    ) -> Optional[Tuple[str, Optional[str]]]:
        try:
            mt = model_type.lower()
            if mt == "flux":
                return await self._generate_flux_image(prompt, scene_id, frame_type, **kwargs)
            elif mt == "midjourney":
                return await self._generate_midjourney_image(prompt, scene_id, frame_type, **kwargs)
            elif mt == "kling" or mt == "可灵":
                return await self._generate_kling_image(prompt, scene_id, frame_type, **kwargs)
            elif mt == "jimo" or mt == "即梦":
                return await self._generate_jimo_image(prompt, scene_id, frame_type, **kwargs)
            elif mt == "liblib" or mt == "星流":
                return await self._generate_liblib_image(prompt, scene_id, frame_type, **kwargs)
            else:
                logger.error(f"不支持的模型类型: {model_type}")
                return None
        except Exception as e:
            logger.error(f"生成图片失败: {e}", exc_info=True)
            return None
    
    def _sanitize_url(self, u: str) -> str:
        if not isinstance(u, str):
            return u
        s = u.strip()
        # 去除可能包裹的反引号或引号
        s = s.strip('`').strip('"').strip("'")
        # 移除多余空格
        s = re.sub(r"\s+", "", s)
        return s
    
    async def _generate_flux_image(
        self,
        prompt: str,
        scene_id: Optional[int],
        frame_type: Optional[str],
        **kwargs
    ) -> Optional[Tuple[str, Optional[str]]]:
        """使用 Flux API 生成图片"""
        try:
            # Flux API 配置（需要用户配置API密钥和URL）
            api_key = getattr(settings, 'FLUX_API_KEY', None)
            api_url = getattr(settings, 'FLUX_API_URL', 'https://api.flux.com/v1/images/generations')
            
            if not api_key:
                logger.warning("Flux API密钥未配置，使用模拟生成")
                mock = await self._mock_generate_image(prompt, scene_id, frame_type, **kwargs)
                return (mock, None) if mock else None
            
            async with httpx.AsyncClient(timeout=120.0) as client:
                # Flux API 请求格式
                response = await client.post(
                    api_url,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "prompt": prompt,
                        "model": kwargs.get("model", "flux-pro"),
                        "size": kwargs.get("size", "1024x1024"),
                        "aspect_ratio": kwargs.get("aspect_ratio", "9:16"),  # 短视频比例
                        "output_format": "jpeg",
                        "num_images": 1
                    }
                )
                response.raise_for_status()
                data = response.json()
                
                # 提取图片URL或base64数据
                local_url = None
                source_url = None
                if "data" in data and len(data["data"]) > 0:
                    if "url" in data["data"][0]:
                        source_url = self._sanitize_url(data["data"][0]["url"])
                        async with httpx.AsyncClient() as download_client:
                            img_response = await download_client.get(source_url)
                            img_response.raise_for_status()
                            local_url = await self._save_image(img_response.content, scene_id, frame_type, **kwargs)
                    elif "b64_json" in data["data"][0]:
                        # 如果是base64编码的图片
                        image_data = base64.b64decode(data["data"][0]["b64_json"])
                        local_url = await self._save_image(image_data, scene_id, frame_type, **kwargs)
                
                return (local_url, source_url) if local_url else None
        except Exception as e:
            logger.error(f"Flux图片生成失败: {e}", exc_info=True)
            mock = await self._mock_generate_image(prompt, scene_id, frame_type, **kwargs)
            return (mock, None) if mock else None
    
    async def _generate_midjourney_image(
        self,
        prompt: str,
        scene_id: Optional[int],
        frame_type: Optional[str],
        **kwargs
    ) -> Optional[Tuple[str, Optional[str]]]:
        """使用 Midjourney API 生成图片"""
        try:
            # Midjourney API 配置（通常需要通过代理服务）
            api_key = getattr(settings, 'MIDJOURNEY_API_KEY', None)
            api_url = getattr(settings, 'MIDJOURNEY_API_URL', None)
            
            if not api_key or not api_url:
                logger.warning("Midjourney API配置未完成，使用模拟生成")
                mock = await self._mock_generate_image(prompt, scene_id, frame_type)
                return (mock, None) if mock else None
            
            async with httpx.AsyncClient(timeout=180.0) as client:
                # Midjourney API 请求格式（根据实际API调整）
                response = await client.post(
                    api_url,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "prompt": prompt,
                        "aspect_ratio": kwargs.get("aspect_ratio", "9:16"),
                        "mode": kwargs.get("mode", "relax")
                    }
                )
                response.raise_for_status()
                data = response.json()
                
                # 提取图片URL
                local_url = None
                source_url = None
                if "image_url" in data:
                    source_url = self._sanitize_url(data["image_url"])
                elif "url" in data:
                    source_url = self._sanitize_url(data["url"])
                
                # 如果返回的是URL，下载并保存
                if source_url:
                    async with httpx.AsyncClient() as download_client:
                        img_response = await download_client.get(source_url)
                        img_response.raise_for_status()
                        local_url = await self._save_image(img_response.content, scene_id, frame_type, **kwargs)
                
                return (local_url, source_url) if local_url else None
        except Exception as e:
            logger.error(f"Midjourney图片生成失败: {e}", exc_info=True)
            mock = await self._mock_generate_image(prompt, scene_id, frame_type, **kwargs)
            return (mock, None) if mock else None
    
    async def _generate_kling_image(
        self,
        prompt: str,
        scene_id: Optional[int],
        frame_type: Optional[str],
        **kwargs
    ) -> Optional[Tuple[str, Optional[str]]]:
        """使用可灵（Kling）API 生成图片"""
        try:
            # 可灵 API 配置
            api_key = getattr(settings, 'KLING_API_KEY', None)
            api_url = getattr(settings, 'KLING_API_URL', 'https://api.klingai.com/v1/images/generate')
            
            if not api_key:
                logger.warning("可灵API密钥未配置，使用模拟生成")
                mock = await self._mock_generate_image(prompt, scene_id, frame_type)
                return (mock, None) if mock else None
            
            async with httpx.AsyncClient(timeout=120.0) as client:
                # 可灵 API 请求格式
                response = await client.post(
                    api_url,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "prompt": prompt,
                        "aspect_ratio": kwargs.get("aspect_ratio", "9:16"),
                        "style": kwargs.get("style", "realistic")
                    }
                )
                response.raise_for_status()
                data = response.json()
                
                # 提取图片URL或base64数据
                local_url = None
                source_url = None
                if "data" in data and len(data["data"]) > 0:
                    if "url" in data["data"][0]:
                        source_url = self._sanitize_url(data["data"][0]["url"])
                        # 下载并保存
                        async with httpx.AsyncClient() as download_client:
                            img_response = await download_client.get(source_url)
                            img_response.raise_for_status()
                            local_url = await self._save_image(img_response.content, scene_id, frame_type, **kwargs)
                    elif "b64_json" in data["data"][0]:
                        image_data = base64.b64decode(data["data"][0]["b64_json"])
                        local_url = await self._save_image(image_data, scene_id, frame_type, **kwargs)
                
                return (local_url, source_url) if local_url else None
        except Exception as e:
            logger.error(f"可灵图片生成失败: {e}", exc_info=True)
            mock = await self._mock_generate_image(prompt, scene_id, frame_type, **kwargs)
            return (mock, None) if mock else None
    
    async def _generate_jimo_image(
        self,
        prompt: str,
        scene_id: Optional[int],
        frame_type: Optional[str],
        **kwargs
    ) -> Optional[Tuple[str, Optional[str]]]:
        """使用即梦（Jimo）API 生成图片 - 使用 Bearer Token 认证"""
        try:
            # 即梦 API 配置
            api_key = getattr(settings, 'JIMO_API_KEY', None)
            api_url = getattr(settings, 'JIMO_API_URL', "https://ark-cn-beijing.bytedance.net/api/v3/images/generations")
            model = getattr(settings, 'JIMO_MODEL', None)
            
            # 如果没有配置 JIMO_API_KEY，尝试使用 VOLCENGINE_API_KEY
            if not api_key:
                api_key = getattr(settings, 'VOLCENGINE_API_KEY', None)
                
            if not api_key or not model:
                logger.warning("即梦API配置未完成（需要API Key和模型名称），使用模拟生成")
                mock = await self._mock_generate_image(prompt, scene_id, frame_type, **kwargs)
                return (mock, None) if mock else None
            
            # 构建图片尺寸（优先使用kwargs中的size，否则默认2K）
            size = kwargs.get("size")
            if not size:
                size = "2K"
            
            def normalize_image_urls(urls):
                base = settings.PUBLIC_BASE_URL or ("http://localhost:8000" if getattr(settings, "DEBUG", False) else None)
                result = []
                for u in urls or []:
                    if not u:
                        continue
                    if u.startswith("data:image/"):
                        result.append(u)
                        continue
                    if u.startswith("http://") or u.startswith("https://"):
                        p = urlparse(u)
                        if p.scheme in ("http", "https") and p.netloc:
                            result.append(u)
                        continue
                    if u.startswith("static/"):
                        u = "/" + u
                    if u.startswith("/static/") and base:
                        abs_url = urljoin(base.rstrip("/") + "/", u.lstrip("/"))
                        result.append(abs_url)
                return result
            
            def to_data_uri_if_local(u: str) -> Optional[str]:
                if u.startswith("data:image/"):
                    return u
                if u.startswith("http://") or u.startswith("https://"):
                    p = urlparse(u)
                    host = (p.hostname or "").lower()
                    if host and host not in ("localhost", "127.0.0.1", "::1"):
                        return u
                    from backend.app.utils.paths import get_static_dir
                    static_dir = get_static_dir()
                    local_path = None
                    if p.path.startswith("/static/"):
                        local_path = static_dir / p.path[len("/static/"):]
                    if not local_path:
                        return None
                else:
                    from backend.app.utils.paths import get_static_dir
                    static_dir = get_static_dir()
                    local_path = None
                    if u.startswith("/static/"):
                        local_path = static_dir / u[len("/static/"):]
                    elif u.startswith("static/"):
                        # 提取相对于 static 的路径
                        rel_path = u[len("static/"):]
                        local_path = static_dir / rel_path
                    if not local_path:
                        return None
                if not local_path.exists():
                    return None
                try:
                    data = local_path.read_bytes()
                    b64 = base64.b64encode(data).decode("utf-8")
                    mime, _ = mimetypes.guess_type(str(local_path))
                    if not mime or not mime.startswith("image/"):
                        ext = local_path.suffix.lower().strip(".")
                        fmt = ext if ext in ("png", "jpeg", "jpg", "webp", "gif") else "jpeg"
                        mime = f"image/{'jpeg' if fmt=='jpg' else fmt}"
                    return f"data:{mime};base64,{b64}"
                except Exception:
                    return None
            
            def build_jimo_images(urls):
                normalized = normalize_image_urls(urls)
                images = []
                for u in normalized:
                    if u.startswith("data:image/"):
                        images.append(u)
                        continue
                    p = urlparse(u) if (u.startswith("http://") or u.startswith("https://")) else None
                    host = (p.hostname or "").lower() if p else ""
                    if host in ("localhost", "127.0.0.1", "::1") or (u.startswith("http") is False):
                        data_uri = to_data_uri_if_local(u)
                        if data_uri:
                            images.append(data_uri)
                    else:
                        images.append(u)
                return images
            
            normalized_images = []
            orig_images = kwargs.get("image_urls") or []
            if orig_images:
                normalized_images = build_jimo_images(orig_images)
                if len(normalized_images) < len(orig_images):
                    logger.warning(f"参考图URL无效已忽略: {len(orig_images) - len(normalized_images)}")
            
            payload = {
                "model": model,
                "prompt": prompt,
                "response_format": "url",
                "size": size,
                "stream": False,
                "watermark": True,
                "sequential_image_generation": "disabled"
            }
            
            if normalized_images:
                is_seededit_i2i = ("seededit" in (model or "").lower()) and ("i2i" in (model or "").lower())
                if is_seededit_i2i:
                    payload["image"] = normalized_images[0]
                else:
                    payload["image"] = normalized_images

            print(f"--------------------------------------------------", flush=True)
            print(f"[Jimo API Request] URL: {api_url}", flush=True)
            # 构造可读的payload摘要，避免打印真实图片URL或data URI
            image_labels = kwargs.get("image_labels") or (["参考图"] * len(orig_images))
            payload_summary = {
                "model": payload.get("model"),
                "response_format": payload.get("response_format"),
                "size": payload.get("size"),
                "stream": payload.get("stream"),
                "watermark": payload.get("watermark"),
                "sequential_image_generation": payload.get("sequential_image_generation"),
                "images": image_labels
            }
            print(f"[Jimo API Request] Payload Summary: {payload_summary}", flush=True)
            print(f"--------------------------------------------------", flush=True)
            
            async with httpx.AsyncClient(timeout=120.0) as client:
                logger.info(f"调用即梦API: {api_url}, 模型: {model}")
                response = await client.post(
                    api_url,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {api_key}"
                    },
                    json=payload
                )

                print(f"--------------------------------------------------", flush=True)
                print(f"[Jimo API Response] Status: {response.status_code}", flush=True)
                # 打印响应摘要而非原始内容，避免泄露图片URL
                try:
                    resp_json = response.json()
                    resp_summary = {
                        "model": resp_json.get("model"),
                        "created": resp_json.get("created"),
                        "data_count": len(resp_json.get("data") or []),
                        "first_size": ((resp_json.get("data") or [{}])[0]).get("size")
                    }
                    print(f"[Jimo API Response] Summary: {resp_summary}", flush=True)
                except Exception:
                    print(f"[Jimo API Response] Summary: <unparsable>", flush=True)
                print(f"--------------------------------------------------", flush=True)
                
                if response.status_code != 200:
                    logger.error(f"即梦API请求失败: {response.status_code} - {response.text}")
                    return await self._mock_generate_image(prompt, scene_id, frame_type, **kwargs)
                
                data = response.json()
                
                # 提取图片URL
                local_url = None
                source_url = None
                if "data" in data and len(data["data"]) > 0:
                    if "url" in data["data"][0]:
                        source_url = self._sanitize_url(data["data"][0]["url"])
                        # 下载并保存
                        async with httpx.AsyncClient() as download_client:
                            img_response = await download_client.get(source_url)
                            img_response.raise_for_status()
                            local_url = await self._save_image(img_response.content, scene_id, frame_type, **kwargs)
                    elif "b64_json" in data["data"][0]:
                        image_data = base64.b64decode(data["data"][0]["b64_json"])
                        local_url = await self._save_image(image_data, scene_id, frame_type, **kwargs)
                
                return (local_url, source_url) if local_url else None
                
        except Exception as e:
            logger.error(f"即梦图片生成失败: {e}", exc_info=True)
            mock = await self._mock_generate_image(prompt, scene_id, frame_type, **kwargs)
            return (mock, None) if mock else None

    async def _generate_liblib_image(
        self,
        prompt: str,
        scene_id: Optional[int],
        frame_type: Optional[str],
        **kwargs
    ) -> Optional[Tuple[str, Optional[str]]]:
        """使用 LiblibAI (星流) API 生成图片"""
        try:
            # LiblibAI API 配置
            access_key = getattr(settings, 'LIBLIB_ACCESS_KEY', None)
            secret_key = getattr(settings, 'LIBLIB_SECRET_KEY', None)
            # 默认使用搜索到的 Endpoint
            api_url = getattr(settings, 'LIBLIB_API_URL', 'https://openapi.liblibai.cloud/api/generate/webui/text2img')
            
            if not access_key or not secret_key:
                logger.warning("LiblibAI API配置未完成（需要AccessKey和SecretKey），使用模拟生成")
                mock = await self._mock_generate_image(prompt, scene_id, frame_type, **kwargs)
                return (mock, None) if mock else None
            
            # 1. 准备请求参数 (Query Params for Signature)
            timestamp = str(int(time.time() * 1000))
            nonce = str(uuid.uuid4())
            
            query_params = {
                "AccessKey": access_key,
                "Timestamp": timestamp,
                "SignatureNonce": nonce,
            }
            
            # 生成签名
            signature = self._generate_liblib_signature(query_params, "POST", api_url, secret_key)
            query_params["Signature"] = signature
            
            # 2. 准备请求体 (JSON Body)
            payload = {
                "prompt": prompt,
                "negative_prompt": kwargs.get("negative_prompt", "nsfw, lowres, bad anatomy, bad hands, text, error, missing fingers, extra digit, fewer digits, cropped, worst quality, low quality, normal quality, jpeg artifacts, signature, watermark, username, blurry"),
                "steps": kwargs.get("steps", 25),
                "cfg_scale": kwargs.get("cfg_scale", 7.0),
                "batch_size": 1,
                "width": 1024,
                "height": 1024,
                "sampler_index": "Euler a"
            }
            
            # 处理宽高比
            aspect_ratio = kwargs.get("aspect_ratio", "9:16")
            if aspect_ratio == "9:16":
                payload["width"] = 768
                payload["height"] = 1344
            elif aspect_ratio == "16:9":
                payload["width"] = 1344
                payload["height"] = 768
            elif aspect_ratio == "1:1":
                payload["width"] = 1024
                payload["height"] = 1024
                
            # 3. 发送请求
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    api_url,
                    params=query_params,
                    json=payload,
                    headers={"Content-Type": "application/json"}
                )
                
                if response.status_code != 200:
                    logger.error(f"LiblibAI API请求失败: {response.text}")
                    mock = await self._mock_generate_image(prompt, scene_id, frame_type, **kwargs)
                    return (mock, None) if mock else None
                    
                data = response.json()
                logger.info(f"LiblibAI API响应: {data}")
                
                # 4. 解析响应
                local_url = None
                source_url = None
                
                if "images" in data and len(data["images"]) > 0:
                    # 这是一个 Base64 字符串
                    image_data = base64.b64decode(data["images"][0])
                    local_url = await self._save_image(image_data, scene_id, frame_type, **kwargs)
                elif "data" in data and "url" in data["data"]:
                     # 或者是 URL 结构
                    source_url = self._sanitize_url(data["data"]["url"])
                    async with httpx.AsyncClient() as download_client:
                        img_response = await download_client.get(source_url)
                        img_response.raise_for_status()
                        local_url = await self._save_image(img_response.content, scene_id, frame_type, **kwargs)
                
                return (local_url, source_url) if local_url else None
                
        except Exception as e:
            logger.error(f"LiblibAI图片生成失败: {e}", exc_info=True)
            mock = await self._mock_generate_image(prompt, scene_id, frame_type, **kwargs)
            return (mock, None) if mock else None

    def _generate_liblib_signature(self, params: Dict[str, str], method: str, url: str, secret: str) -> str:
        """生成 LiblibAI API 签名 (基于阿里云风格签名的假设实现)"""
        # 1. 参数排序
        sorted_keys = sorted(params.keys())
        
        # 2. 构造 Canonicalized Query String
        canonicalized_query_string = ""
        for k in sorted_keys:
            v = params[k]
            canonicalized_query_string += "&" + self._percent_encode(k) + "=" + self._percent_encode(v)
        
        # 去掉第一个 &
        canonicalized_query_string = canonicalized_query_string[1:]
        
        # 3. 构造 StringToSign
        string_to_sign = method.upper() + "&" + self._percent_encode("/") + "&" + self._percent_encode(canonicalized_query_string)
        
        # 4. 计算 HMAC-SHA1
        key = secret + "&"
        signature = hmac.new(key.encode("utf-8"), string_to_sign.encode("utf-8"), hashlib.sha1).digest()
        signature_base64 = base64.b64encode(signature).decode("utf-8")
        
        return signature_base64

    def _percent_encode(self, s: str) -> str:
        """URL编码 (RFC 3986)"""
        res = urllib.parse.quote(str(s).encode("utf8"), safe="")
        res = res.replace("+", "%20").replace("*", "%2A").replace("%7E", "~")
        return res
    
    async def _save_image(
        self,
        image_data: bytes,
        scene_id: Optional[int],
        frame_type: Optional[str],
        **kwargs
    ) -> str:
        """保存图片到本地
        
        Args:
            image_data: 图片二进制数据
            scene_id: 场景ID（可选）
            frame_type: 帧类型 ("start" or "end")（可选）
            **kwargs: 支持 'output_path' 和 'filename' 参数自定义保存路径
            
        Returns:
            图片URL路径
        """
        
        if "output_dir" in kwargs and "filename" in kwargs:
            # 自定义保存路径
            output_dir = Path(kwargs["output_dir"])
            # 确保是相对于 static 目录或者绝对路径
            # 这里假设 output_dir 是相对于 self.output_dir 的父级 static/images/
            # 为了简单起见，我们假设 output_dir 是绝对路径或者相对于项目根目录
            
            # 安全起见，我们基于 self.output_dir (static/images/scenes) 的父级 static/images
            base_dir = self.output_dir.parent
            target_dir = base_dir / kwargs["output_dir"]
            target_dir.mkdir(parents=True, exist_ok=True)
            
            filename = kwargs["filename"]
            filepath = target_dir / filename
            
            with open(filepath, "wb") as f:
                f.write(image_data)
                
            return f"/static/images/{kwargs['output_dir']}/{filename}"
             
        # 默认场景图片保存逻辑
        if scene_id is None or frame_type is None:
            raise ValueError("Must provide scene_id and frame_type, or output_dir and filename")

        # 创建场景目录
        scene_dir = self.output_dir / str(scene_id)
        scene_dir.mkdir(parents=True, exist_ok=True)
        
        # 确定文件名
        filename = f"{frame_type}.jpg"
        filepath = scene_dir / filename
        
        # 保存图片
        with open(filepath, "wb") as f:
            f.write(image_data)
        
        # 返回URL路径
        url_path = f"/static/images/scenes/{scene_id}/{filename}"
        return url_path
    
    async def _mock_generate_image(
        self,
        prompt: str,
        scene_id: Optional[int],
        frame_type: Optional[str],
        **kwargs
    ) -> Optional[str]:
        """模拟图片生成（用于测试或API未配置时）
        
        注意：这只是占位功能，实际使用时需要配置真实的API
        """
        logger.info(f"模拟生成图片: scene_id={scene_id}, frame_type={frame_type}, prompt={prompt[:50]}...")
        
        # 尝试使用已存在的图片作为占位图
        from backend.app.utils.paths import get_static_dir
        static_dir = get_static_dir()
        placeholder_path = static_dir / "images" / "scenes" / "24" / "start.png"
        if placeholder_path.exists():
            with open(placeholder_path, "rb") as f:
                image_data = f.read()
            return await self._save_image(image_data, scene_id, frame_type, **kwargs)
            
        return None


# 创建全局实例
image_service = ImageService()
