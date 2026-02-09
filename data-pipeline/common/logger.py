"""데이터 파이프라인 공통 로거 설정"""

import logging
import sys


def get_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """표준 포맷의 로거를 생성하여 반환한다."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            "[%(asctime)s] %(levelname)-7s %(name)s — %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger
