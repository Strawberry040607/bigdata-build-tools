"""
SSH Service - Handle SSH connections and remote command execution
"""
import asyncio
from typing import Optional, Dict, Any, Callable
from fabric import Connection
from paramiko import RSAKey, AuthenticationException
from io import StringIO
import socket


class SSHService:
    """Service for SSH operations"""
    
    def __init__(self, timeout: int = 30):
        self.timeout = timeout
    
    def _get_connection(
        self,
        hostname: str,
        port: int,
        username: str,
        password: Optional[str] = None,
        private_key: Optional[str] = None
    ) -> Connection:
        """Create SSH connection"""
        connect_kwargs = {}
        
        if password:
            connect_kwargs["password"] = password
        elif private_key:
            key_file = StringIO(private_key)
            connect_kwargs["pkey"] = RSAKey.from_private_key(key_file)
        
        return Connection(
            host=hostname,
            port=port,
            user=username,
            connect_kwargs=connect_kwargs,
            connect_timeout=self.timeout
        )
    
    async def test_connection(
        self,
        hostname: str,
        port: int,
        username: str,
        password: Optional[str] = None,
        private_key: Optional[str] = None
    ) -> Dict[str, Any]:
        """Test SSH connection and get system info"""
        try:
            conn = self._get_connection(hostname, port, username, password, private_key)
            
            # Run in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            
            def _test():
                with conn:
                    # Get system information
                    hostname_result = conn.run("hostname", hide=True, warn=True)
                    os_result = conn.run("cat /etc/os-release | grep PRETTY_NAME | cut -d'\"' -f2", hide=True, warn=True)
                    kernel_result = conn.run("uname -r", hide=True, warn=True)
                    memory_result = conn.run("free -h | grep Mem | awk '{print $2}'", hide=True, warn=True)
                    cpu_result = conn.run("nproc", hide=True, warn=True)
                    
                    return {
                        "success": True,
                        "message": "连接成功",
                        "system_info": {
                            "hostname": hostname_result.stdout.strip() if hostname_result.ok else "N/A",
                            "os": os_result.stdout.strip() if os_result.ok else "N/A",
                            "kernel": kernel_result.stdout.strip() if kernel_result.ok else "N/A",
                            "memory": memory_result.stdout.strip() if memory_result.ok else "N/A",
                            "cpu_cores": cpu_result.stdout.strip() if cpu_result.ok else "N/A"
                        }
                    }
            
            result = await loop.run_in_executor(None, _test)
            return result
            
        except AuthenticationException:
            return {
                "success": False,
                "message": "认证失败：用户名或密码错误",
                "system_info": None
            }
        except socket.timeout:
            return {
                "success": False,
                "message": "连接超时：请检查主机地址和端口",
                "system_info": None
            }
        except Exception as e:
            return {
                "success": False,
                "message": f"连接失败：{str(e)}",
                "system_info": None
            }
    
    async def execute_command(
        self,
        hostname: str,
        port: int,
        username: str,
        command: str,
        password: Optional[str] = None,
        private_key: Optional[str] = None,
        sudo: bool = False,
        log_callback: Optional[Callable[[str], None]] = None
    ) -> Dict[str, Any]:
        """Execute command on remote host"""
        try:
            conn = self._get_connection(hostname, port, username, password, private_key)
            
            loop = asyncio.get_event_loop()
            
            def _execute():
                with conn:
                    if sudo:
                        result = conn.sudo(command, hide=True, warn=True)
                    else:
                        result = conn.run(command, hide=True, warn=True)
                    
                    return {
                        "success": result.ok,
                        "stdout": result.stdout,
                        "stderr": result.stderr,
                        "return_code": result.return_code
                    }
            
            result = await loop.run_in_executor(None, _execute)
            
            if log_callback:
                await log_callback(f"[{hostname}] {command}\n{result['stdout']}")
            
            return result
            
        except Exception as e:
            error_msg = f"执行失败：{str(e)}"
            if log_callback:
                await log_callback(f"[{hostname}] ERROR: {error_msg}")
            return {
                "success": False,
                "stdout": "",
                "stderr": error_msg,
                "return_code": -1
            }
    
    async def upload_file(
        self,
        hostname: str,
        port: int,
        username: str,
        local_path: str,
        remote_path: str,
        password: Optional[str] = None,
        private_key: Optional[str] = None,
        log_callback: Optional[Callable[[str], None]] = None
    ) -> Dict[str, Any]:
        """Upload file to remote host"""
        try:
            conn = self._get_connection(hostname, port, username, password, private_key)
            
            loop = asyncio.get_event_loop()
            
            def _upload():
                with conn:
                    conn.put(local_path, remote_path)
                    return {"success": True, "message": f"文件已上传到 {remote_path}"}
            
            result = await loop.run_in_executor(None, _upload)
            
            if log_callback:
                await log_callback(f"[{hostname}] Uploaded {local_path} -> {remote_path}")
            
            return result
            
        except Exception as e:
            error_msg = f"上传失败：{str(e)}"
            if log_callback:
                await log_callback(f"[{hostname}] ERROR: {error_msg}")
            return {"success": False, "message": error_msg}
    
    async def download_file(
        self,
        hostname: str,
        port: int,
        username: str,
        remote_path: str,
        local_path: str,
        password: Optional[str] = None,
        private_key: Optional[str] = None
    ) -> Dict[str, Any]:
        """Download file from remote host"""
        try:
            conn = self._get_connection(hostname, port, username, password, private_key)
            
            loop = asyncio.get_event_loop()
            
            def _download():
                with conn:
                    conn.get(remote_path, local_path)
                    return {"success": True, "message": f"文件已下载到 {local_path}"}
            
            result = await loop.run_in_executor(None, _download)
            return result
            
        except Exception as e:
            return {"success": False, "message": f"下载失败：{str(e)}"}
