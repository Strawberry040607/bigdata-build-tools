"""
Tests for common script utilities (download function, user setup)
这些是所有软件安装脚本共享的基础函数
"""
import pytest
from app.services.scripts.common import (
    download_function,
    user_setup_function,
    get_deploy_user,
)


class TestDownloadFunction:
    """Test download function bash code generation"""

    def test_generates_fast_download_function(self):
        """Test that fast_download bash function is generated"""
        result = download_function()

        assert "fast_download()" in result

    def test_contains_download_tools(self):
        """Test that download tools are referenced"""
        result = download_function()

        # Should reference at least some download tools
        tools = ["aria2c", "axel", "wget", "curl"]
        found = [t for t in tools if t in result]
        assert len(found) >= 2, f"Expected ≥2 download tools, found: {found}"

    def test_contains_install_helper(self):
        """Test that auto-install helper function is generated"""
        result = download_function()

        assert "_install_tool()" in result

    def test_has_error_fallback(self):
        """Test that download function has error fallback message"""
        result = download_function()

        assert "所有下载方式均失败" in result


class TestUserSetupFunction:
    """Test user setup / permission management bash functions"""

    def test_generates_setup_deploy_user(self):
        """Test that setup_deploy_user function is generated"""
        result = user_setup_function()

        assert "setup_deploy_user()" in result
        assert "DEPLOY_USER=" in result

    def test_generates_own_dir(self):
        """Test that own_dir function is generated (directory permissions)"""
        result = user_setup_function()

        assert "own_dir()" in result
        assert "chmod" in result
        assert "chown" in result

    def test_generates_safe_path_check(self):
        """Test safe_path_check blocks dangerous paths like / or /etc"""
        result = user_setup_function()

        assert "safe_path_check()" in result
        # Must block root and system directories
        assert "/bin" in result
        assert "/etc" in result
        assert "/usr" in result

    def test_generates_write_user_env(self):
        """Test write_user_env function for environment variable management"""
        result = user_setup_function()

        assert "write_user_env()" in result
        assert "profile" in result  # writes to /etc/profile or ~/.bashrc

    def test_generates_find_java_home(self):
        """Test find_java_home helper for locating JAVA_HOME"""
        result = user_setup_function()

        assert "find_java_home()" in result
        assert "JAVA_HOME" in result

    def test_generates_find_hadoop_home(self):
        """Test find_hadoop_home helper for locating HADOOP_HOME"""
        result = user_setup_function()

        assert "find_hadoop_home()" in result
        assert "HADOOP_HOME" in result

    def test_generates_run_as_user(self):
        """Test run_as_user function for privilege management"""
        result = user_setup_function()

        assert "run_as_user()" in result

    def test_umask_set(self):
        """Test that umask is set for consistent file permissions"""
        result = user_setup_function()

        assert "umask 0022" in result

    def test_min_path_length_check(self):
        """Test that safe_path_check rejects paths shorter than 5 chars"""
        result = user_setup_function()

        assert "#target}" in result or "too short" in result or "太短" in result


class TestDeployUser:
    """Test deploy user configuration"""

    def test_get_deploy_user_returns_string(self):
        """Test that get_deploy_user returns a non-empty string"""
        user = get_deploy_user()

        assert isinstance(user, str)
        assert len(user) > 0

    def test_deploy_user_in_generated_script(self):
        """Test that configured deploy user appears in generated script"""
        user = get_deploy_user()
        result = user_setup_function()

        assert f'DEPLOY_USER="{user}"' in result
