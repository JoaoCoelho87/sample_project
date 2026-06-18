"""Web log generator - creates combined format web server logs"""
import logging
import os
import random
from datetime import datetime, timedelta
from faker import Faker
import gzip

logger = logging.getLogger(__name__)
fake = Faker()

class WebLogGenerator:
    """Generate Apache combined format web server logs"""
    
    # Device user agents
    USER_AGENTS = {
        'Chrome Windows': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Firefox Windows': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
        'Safari macOS': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
        'Chrome macOS': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Chrome Mobile': 'Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36',
        'Safari iOS': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Mobile/15E148 Safari/604.1',
        'Edge Windows': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
        'Chrome Linux': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    }
    
    DEVICE_TYPES = {
        'Chrome Windows': 'Desktop - Windows',
        'Firefox Windows': 'Desktop - Windows',
        'Safari macOS': 'Desktop - macOS',
        'Chrome macOS': 'Desktop - macOS',
        'Chrome Mobile': 'Mobile - Android',
        'Safari iOS': 'Mobile - iOS',
        'Edge Windows': 'Desktop - Windows',
        'Chrome Linux': 'Desktop - Linux',
    }

    USERNAMES = [f"company_user_{i:04d}" for i in range(1, 1001)]
    
    PAGES = [
        '/index.html',
        '/products',
        '/products/detail/123',
        '/cart',
        '/checkout',
        '/login',
        '/register',
        '/account/profile',
        '/orders',
        '/support',
        '/api/products',
        '/api/orders',
        '/api/customers',
        '/search?q=electronics',
        '/category/machinery',
        '/category/chemicals',
    ]
    
    HTTP_STATUS_CODES = [200, 200, 200, 200, 200, 201, 301, 302, 304, 400, 401, 403, 404, 500, 502, 503]
    STATUS_WEIGHTS = [60, 60, 60, 60, 60, 5, 4, 4, 4, 2, 1, 1, 2, 1, 1, 1]  # More 200s, length matches HTTP_STATUS_CODES
    COUNTRIES = ['Argentina', 'Brazil', 'Chile', 'Colombia', 'Mexico', 'USA']
    COUNTRY_WEIGHTS = [35, 24, 14, 10, 10, 7]
    
    @staticmethod
    def generate_ip(country_bias=None):
        """Generate realistic IP address based on country"""
        country_ips = {
            'Argentina': lambda: f"190.{random.randint(1, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}",
            'Brazil': lambda: f"177.{random.randint(1, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}",
            'Chile': lambda: f"186.{random.randint(1, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}",
            'Colombia': lambda: f"201.{random.randint(1, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}",
            'Mexico': lambda: f"187.{random.randint(1, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}",
            'USA': lambda: f"203.{random.randint(1, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}",
        }
        
        if country_bias and country_bias in country_ips:
            return country_ips[country_bias]()
        
        return f"{random.randint(1, 223)}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}"
    
    @staticmethod
    def generate_log_line(base_time):
        """Generate a single Apache combined format log line"""
        # Select user agent and device type
        ua_key = random.choice(list(WebLogGenerator.USER_AGENTS.keys()))
        user_agent = WebLogGenerator.USER_AGENTS[ua_key]
        device_type = WebLogGenerator.DEVICE_TYPES[ua_key]
        
        # Generate log components
        country = random.choices(WebLogGenerator.COUNTRIES, weights=WebLogGenerator.COUNTRY_WEIGHTS, k=1)[0]
        ip = WebLogGenerator.generate_ip(country_bias=country)
        identity = '-'
        username = random.choice(WebLogGenerator.USERNAMES)
        timestamp = base_time.strftime('%d/%b/%Y:%H:%M:%S +0000')
        method = random.choice(['GET', 'POST', 'GET', 'GET', 'GET'])
        path = random.choice(WebLogGenerator.PAGES)
        http_version = 'HTTP/1.1'
        status = random.choices(WebLogGenerator.HTTP_STATUS_CODES, 
                              weights=WebLogGenerator.STATUS_WEIGHTS, k=1)[0]
        response_size = random.choice([0, 100, 500, 1024, 2048, 4096, 8192]) if status == 200 else 0
        referer = random.choice(['-'] * 7 + [f"https://www.b2bsite.com{random.choice(WebLogGenerator.PAGES)}"])
        
        # Format log line
        log_line = f'{ip} {identity} {username} [{timestamp}] "{method} {path} {http_version}" {status} {response_size} "{referer}" "{user_agent}"'
        
        return log_line, device_type, ip
    
    @staticmethod
    def generate_weblog(output_file='data/weblogs.combined', num_logs=50000, malformed_ratio=0.001):
        """Generate web server logs and save to file"""
        
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        
        logger.info(f"Generating {num_logs} web server log entries...")
        
        base_date = datetime.now() - timedelta(days=365)
        
        device_stats = {}
        
        with open(output_file, 'w') as f:
            for i in range(num_logs):
                # Spread logs evenly across the year
                random_offset = timedelta(seconds=random.randint(0, 365*24*3600))
                log_time = base_date + random_offset
                
                if random.random() < malformed_ratio:
                    log_line = f"malformed log entry {i}"
                    device_type = 'Malformed'
                else:
                    log_line, device_type, ip = WebLogGenerator.generate_log_line(log_time)
                f.write(log_line + '\n')
                
                # Track device statistics
                device_stats[device_type] = device_stats.get(device_type, 0) + 1
                
                if (i + 1) % 10000 == 0:
                    logger.info(f"Generated {i + 1} log entries...")
        
        logger.info(f"Web logs saved to {output_file}")
        logger.info("Device distribution:")
        for device, count in sorted(device_stats.items(), key=lambda x: x[1], reverse=True):
            logger.info(f"  {device}: {count}")
        
        return output_file


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    WebLogGenerator.generate_weblog(num_logs=50000)
