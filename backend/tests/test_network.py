#!/usr/bin/env python3
"""
网络连接诊断脚本
用于测试Docker容器是否能正常访问外部API
"""

import asyncio
import socket
import ssl
from urllib.parse import urlparse
import httpx


async def test_dns_resolution(hostname: str):
    """测试DNS解析"""
    print(f"\n1. 测试DNS解析: {hostname}")
    try:
        ip = socket.gethostbyname(hostname)
        print(f"   ✓ DNS解析成功: {hostname} -> {ip}")
        return True
    except socket.gaierror as e:
        print(f"   ✗ DNS解析失败: {e}")
        return False


async def test_tcp_connection(hostname: str, port: int = 443):
    """测试TCP连接"""
    print(f"\n2. 测试TCP连接: {hostname}:{port}")
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(10)
        result = sock.connect_ex((hostname, port))
        sock.close()
        
        if result == 0:
            print(f"   ✓ TCP连接成功")
            return True
        else:
            print(f"   ✗ TCP连接失败，错误码: {result}")
            return False
    except Exception as e:
        print(f"   ✗ TCP连接异常: {e}")
        return False


async def test_ssl_connection(hostname: str):
    """测试SSL/TLS连接"""
    print(f"\n3. 测试SSL/TLS连接: {hostname}")
    try:
        context = ssl.create_default_context()
        with socket.create_connection((hostname, 443), timeout=10) as sock:
            with context.wrap_socket(sock, server_hostname=hostname) as ssock:
                print(f"   ✓ SSL/TLS握手成功")
                print(f"   - 协议版本: {ssock.version()}")
                cert = ssock.getpeercert()
                if cert:
                    print(f"   - 证书主体: {cert.get('subject', 'N/A')}")
                    print(f"   - 证书颁发者: {cert.get('issuer', 'N/A')}")
                return True
    except ssl.SSLError as e:
        print(f"   ✗ SSL/TLS握手失败: {e}")
        return False
    except Exception as e:
        print(f"   ✗ SSL/TLS连接异常: {e}")
        return False


async def test_http_request(url: str, api_key: str = None):
    """测试HTTP请求"""
    print(f"\n4. 测试HTTP请求: {url}")
    
    # 配置超时
    timeout = httpx.Timeout(
        connect=30.0,
        read=30.0,
        write=30.0,
        pool=30.0
    )
    
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
        print(f"   - 使用API Key: {api_key[:10]}...{api_key[-4:]}")
    
    try:
        async with httpx.AsyncClient(timeout=timeout, verify=True) as client:
            # 测试简单的OPTIONS或HEAD请求
            print(f"   - 尝试OPTIONS请求...")
            response = await client.request("OPTIONS", url, headers=headers)
            print(f"   ✓ 服务器响应: {response.status_code}")
            print(f"   - 响应头: {dict(response.headers)}")
            return True
    except httpx.ConnectError as e:
        print(f"   ✗ 连接错误: {e}")
        print(f"   提示: 这通常表示无法建立连接，可能是DNS、防火墙或网络路由问题")
        return False
    except httpx.TimeoutException as e:
        print(f"   ✗ 请求超时: {e}")
        return False
    except Exception as e:
        print(f"   ✗ 请求异常: {type(e).__name__} - {e}")
        return False


async def test_with_ssl_verify_disabled(url: str, api_key: str = None):
    """测试禁用SSL验证的HTTP请求（仅用于诊断）"""
    print(f"\n5. 测试HTTP请求（禁用SSL验证）: {url}")
    print(f"   警告: 这仅用于诊断SSL证书问题，不应在生产环境使用")
    
    timeout = httpx.Timeout(connect=30.0, read=30.0, write=30.0, pool=30.0)
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    
    try:
        async with httpx.AsyncClient(timeout=timeout, verify=False) as client:
            response = await client.request("OPTIONS", url, headers=headers)
            print(f"   ✓ 服务器响应: {response.status_code}")
            print(f"   结论: SSL证书验证可能存在问题")
            return True
    except httpx.ConnectError as e:
        print(f"   ✗ 仍然连接失败: {e}")
        print(f"   结论: 不是SSL证书问题，而是网络连接问题")
        return False
    except Exception as e:
        print(f"   ✗ 请求异常: {type(e).__name__} - {e}")
        return False


async def main():
    """主测试流程"""
    print("=" * 70)
    print("网络连接诊断工具")
    print("=" * 70)
    
    # 测试目标
    test_urls = [
        "https://ark-cn-beijing.bytedance.net/api/v3/images/generations",  # 即梦API
        "https://www.baidu.com",  # 百度（测试基本互联网连接）
        "https://www.google.com",  # Google（测试国际互联网连接）
    ]
    
    for url in test_urls:
        print(f"\n{'=' * 70}")
        print(f"测试目标: {url}")
        print(f"{'=' * 70}")
        
        parsed = urlparse(url)
        hostname = parsed.hostname
        
        # 执行测试
        dns_ok = await test_dns_resolution(hostname)
        if not dns_ok:
            print(f"\n   跳过后续测试（DNS解析失败）")
            continue
        
        tcp_ok = await test_tcp_connection(hostname)
        if not tcp_ok:
            print(f"\n   跳过后续测试（TCP连接失败）")
            continue
        
        ssl_ok = await test_ssl_connection(hostname)
        http_ok = await test_http_request(url)
        
        if not http_ok:
            await test_with_ssl_verify_disabled(url)
    
    # 总结
    print(f"\n{'=' * 70}")
    print("诊断完成")
    print("=" * 70)
    print("\n如果所有测试都失败，可能的原因：")
    print("1. Docker容器网络配置问题 - 检查 docker-compose.yml 中的网络设置")
    print("2. 宿主机防火墙阻止 - 检查防火墙规则")
    print("3. DNS配置问题 - 确认 docker-compose.yml 中的 dns 配置")
    print("4. 需要代理服务器 - 如果在企业网络中，可能需要配置HTTP_PROXY")
    print("\n如果只有即梦API失败，可能的原因：")
    print("1. API密钥未配置或错误")
    print("2. API端点URL配置错误")
    print("3. 即梦服务暂时不可用")
    print("\n如果只有SSL/TLS测试失败：")
    print("1. 容器缺少CA证书 - 检查基础镜像是否包含 ca-certificates")
    print("2. 系统时间不正确 - 检查容器和宿主机时间")


if __name__ == "__main__":
    asyncio.run(main())
