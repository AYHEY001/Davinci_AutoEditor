# -*- coding: utf-8 -*-
"""
AI Auto Editor - DaVinci Resolve Plugin
Setup configuration
"""

from setuptools import setup, find_packages
import os

# 读取 README
def read_readme():
    path = os.path.join(os.path.dirname(__file__), "README.md")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    return ""

# 读取 requirements
def read_requirements():
    path = os.path.join(os.path.dirname(__file__), "requirements.txt")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return [line.strip() for line in f if line.strip() and not line.startswith("#")]
    return []

setup(
    name="daVinci-AutoEditor",
    version="1.0.0",
    description="AI-powered video editor for DaVinci Resolve - 自动剪辑语气词和多机位切换",
    long_description=read_readme(),
    long_description_content_type="text/markdown",
    author="AI Auto Editor Team",
    author_email="contact@aieditor.dev",
    url="https://github.com/aieditor/daVinci-AutoEditor",
    license="MIT",
    
    packages=find_packages(exclude=["tests", "docs"]),
    
    install_requires=read_requirements(),
    
    python_requires=">=3.10",
    
    entry_points={
        "console_scripts": [
            "ai-auto-editor=main:main",
        ],
    },
    
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: Microsoft :: Windows",
        "Operating System :: MacOS",
        "Operating System :: POSIX :: Linux",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Multimedia :: Video",
        "Topic :: Multimedia :: Video :: Conversion",
    ],
    
    keywords="davinci resolve video editing ai filler words multicam",
    
    project_urls={
        "Bug Tracker": "https://github.com/aieditor/daVinci-AutoEditor/issues",
        "Documentation": "https://docs.aieditor.dev",
    },
)