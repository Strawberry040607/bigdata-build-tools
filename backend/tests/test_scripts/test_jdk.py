"""
Tests for JDK script generator
确保生成的 bash 脚本结构正确、包含必要的标记和安全检查
"""
import pytest
from app.services.scripts.jdk import generate_jdk_install_script


class TestJDKScriptGeneration:
    """Test JDK installation script generation"""

    def test_basic_script_structure(self, sample_jdk_params):
        """Test that a valid bash script is generated with correct structure"""
        script = generate_jdk_install_script(**sample_jdk_params)

        assert script.startswith("#!/bin/bash")
        assert "set -euo pipefail" in script

    def test_parameters_embedded_correctly(self, sample_jdk_params):
        """Test that all parameters are correctly embedded in the script"""
        script = generate_jdk_install_script(**sample_jdk_params)

        assert 'VENDOR="temurin"' in script
        assert 'VERSION="17"' in script
        assert 'FULL_VERSION="17.0.10+7"' in script
        assert 'DOWNLOAD_URL="https://example.com/jdk-17.tar.gz"' in script
        assert 'INSTALL_PATH="/opt/module/jdk17"' in script
        assert 'SET_ENV="true"' in script

    def test_progress_markers_present(self, sample_jdk_params):
        """Test that script contains [PROGRESS:xx] markers for Agent tracking"""
        script = generate_jdk_install_script(**sample_jdk_params)

        assert "[PROGRESS:5]" in script
        assert "[PROGRESS:10]" in script
        assert "[PROGRESS:50]" in script
        assert "[PROGRESS:100]" in script

    def test_status_markers_present(self, sample_jdk_params):
        """Test that script contains [STATUS:success/failed] markers"""
        script = generate_jdk_install_script(**sample_jdk_params)

        assert "[STATUS:success]" in script
        assert "[STATUS:failed]" in script

    def test_env_setup_enabled(self, sample_jdk_params):
        """Test script with set_env=True configures environment variables"""
        script = generate_jdk_install_script(**sample_jdk_params)

        assert 'SET_ENV="true"' in script
        assert "write_user_env" in script
        assert "JAVA_HOME" in script

    def test_env_setup_disabled(self, sample_jdk_params):
        """Test script with set_env=False skips environment variable configuration"""
        params = {**sample_jdk_params, "set_env": False}
        script = generate_jdk_install_script(**params)

        assert 'SET_ENV="false"' in script
        assert "跳过环境变量配置" in script

    def test_safe_path_check_included(self, sample_jdk_params):
        """Test that script validates install path against dangerous directories"""
        script = generate_jdk_install_script(**sample_jdk_params)

        assert "safe_path_check" in script

    def test_download_function_included(self, sample_jdk_params):
        """Test that download helper functions are embedded"""
        script = generate_jdk_install_script(**sample_jdk_params)

        assert "fast_download" in script

    def test_error_handling(self, sample_jdk_params):
        """Test that script has proper error handling with exit codes"""
        script = generate_jdk_install_script(**sample_jdk_params)

        assert "exit 1" in script
        # Should check download file size
        assert "FILE_SIZE" in script

    def test_verification_step(self, sample_jdk_params):
        """Test that script verifies java binary after installation"""
        script = generate_jdk_install_script(**sample_jdk_params)

        assert "java -version" in script
        assert "JAVA_BIN" in script

    def test_different_vendors(self):
        """Test script generation with different JDK vendors"""
        vendors = [
            ("oracle", "Oracle JDK"),
            ("temurin", "Eclipse Temurin"),
            ("dragonwell", "Alibaba Dragonwell"),
        ]
        for vendor, vendor_name in vendors:
            script = generate_jdk_install_script(
                vendor=vendor,
                vendor_name=vendor_name,
                version="17",
                full_version="17.0.10",
                download_url="https://example.com/jdk.tar.gz",
                install_path="/opt/module/jdk17",
            )
            assert f'VENDOR="{vendor}"' in script
            assert vendor_name in script

    def test_cleanup_temp_files(self, sample_jdk_params):
        """Test that script cleans up temporary files after extraction"""
        script = generate_jdk_install_script(**sample_jdk_params)

        assert "rm -f" in script   # remove tar.gz
        assert "rm -rf" in script  # remove extract tmp dir
