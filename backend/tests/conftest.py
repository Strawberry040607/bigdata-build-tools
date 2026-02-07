"""
Test Configuration & Shared Fixtures
"""
import pytest


@pytest.fixture
def sample_jdk_params():
    """Sample parameters for JDK script generation"""
    return {
        "vendor": "temurin",
        "vendor_name": "Eclipse Temurin",
        "version": "17",
        "full_version": "17.0.10+7",
        "download_url": "https://example.com/jdk-17.tar.gz",
        "install_path": "/opt/module/jdk17",
        "set_env": True,
    }


@pytest.fixture
def sample_hadoop_params():
    """Sample parameters for Hadoop script generation"""
    return {
        "version": "3.3.6",
        "download_url": "https://example.com/hadoop-3.3.6.tar.gz",
        "install_path": "/opt/module/hadoop",
        "set_env": True,
    }
