"""
豆瓣电影Top250爬虫
功能：爬取豆瓣电影Top250的所有电影信息，并保存为CSV文件
"""

import requests
from lxml import etree
import csv
import time
import random
from urllib.parse import urljoin
import os
import re

class DoubanMovieCrawler:
    def __init__(self):
        # 基础URL
        self.base_url = "https://movie.douban.com/top250"
        
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36 Edg/145.0.0.0',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
            'Referer': 'https://www.douban.com/',
        }
        
        # 代理列表（可选，如果被封IP可以使用）
        self.proxies = None
        # 如果需要使用代理，取消下面的注释并填入代理地址
        # self.proxies = {
        #     'http': 'http://your_proxy:port',
        #     'https': 'https://your_proxy:port'
        # }
        
        # 存储所有电影数据
        self.movies = []

    def get_page_urls(self):
        """生成所有页面的URL"""
        urls = []
        for start in range(0, 250, 25):  # 豆瓣每页25部电影，共10页
            url = f"{self.base_url}?start={start}"
            urls.append(url)
        return urls
        
    def get_page_content(self,url,retry=3):
        """获取页面内容"""
        for attempt in range(retry):
            try:
                time.sleep(random.uniform(1,3))
                response=requests.get(url,headers=self.headers,proxies=self.proxies,timeout=10)
            
                # 检查响应状态
                if response.status_code == 200:
                    # 设置编码
                    response.encoding = 'utf-8'
                    return response.text
                elif response.status_code == 403:
                    print(f"访问被拒绝 (403): {url}")
                    return None
                elif response.status_code == 404:
                    print(f"页面不存在 (404): {url}")
                    return None
                else:
                    print(f"请求失败，状态码: {response.status_code}, URL: {url}")

            except requests.exceptions.Timeout:
                print(f"请求超时，正在重试... ({attempt + 1}/{retry}) URL: {url}")
            except requests.exceptions.ConnectionError:
                print(f"连接错误，正在重试... ({attempt + 1}/{retry}) URL: {url}")
            except requests.exceptions.RequestException as e:
                print(f"请求异常 ({attempt+1}/{retry}): {url}, 错误: {e}")
            
            if attempt<retry-1:
                time.sleep(random.uniform(2,5))
        print(f"重试{retry}次后仍然失败：{url}")
        return None

    def parse_movie_info(self,movie_elem):
        """解析单个电影信息"""
        try:
            # 电影名称
            title=movie_elem.xpath('.//span[@class="title"][1]/text()')
            title=title[0] if title else 'N/A'

            # 英文/别名
            title_english=movie_elem.xpath('.//span[@class="title"][position()>1]/text()')
            title_english=[t.strip().strip('/').strip() for t in title_english if t.strip()]
            other_title=movie_elem.xpath('.//span[@class="other"]/text()')
            other_title=[t.strip().strip('/').strip() for t in other_title if t.strip()]
            title_sum="/".join(title_english+other_title) if (title_english or other_title) else 'N/A'
            title_sum = re.sub(r'\s*/\s*', ' / ', title_sum) if title_sum != 'N/A' else title_sum

            # 评分
            rating=movie_elem.xpath('.//span[@class="rating_num"]/text()')
            rating=rating[0] if rating else 'N/A'

            # 评价人数
            rating_people_num=movie_elem.xpath('.//span[@class="rating_num"]//following-sibling::span[2]/text()')
            if rating_people_num:
                rating_people_num=rating_people_num[0].replace('人评价', '')
            else:
                rating_people_num='N/A'

            # 简介
            quote = movie_elem.xpath('.//p[@class="quote"]/span/text()')
            quote = quote[0].strip() if quote else 'N/A'

            # 链接详情
            detail_url=movie_elem.xpath('.//div[@class="hd"]/a/@href')
            detail_url=detail_url[0] if detail_url else 'N/A'

            # 获取电影类型、国家、年份等信息
            info=movie_elem.xpath('.//div[@class="bd"]/p[1]/text()')

            # 清理和提取信息
            director_actors = ""
            movie_type = ""
            country_year = ""

            if len(info)>=2:
                # 导演和演员信息
                director_actors = info[0].strip()
                # 电影类型、国家和年份信息
                type_info=info[1].strip().split('/')
                if len(type_info)>=3:
                    year=type_info[0].strip().split(' ')[0]
                    country=type_info[1].strip()
                    movie_type=type_info[2].strip() if len(type_info)>=3 else 'N/A'
                    country_year=f"{country}/{year}"

            # 电影排名
            rank=movie_elem.xpath('.//div[@class="pic"]/em/text()')
            rank=rank[0] if rank else 'N/A'

            movie_info = {
                '排名': rank,
                '电影名称': title,
                '英文名/别名': title_sum,
                '评分': rating,
                '评分人数': rating_people_num,
                '简介': quote,
                '导演演员': director_actors,
                '国家/年份': country_year,
                '类型': movie_type,
                '详情链接': detail_url
            }
            
            return movie_info

        except Exception as e:
            print(f"解析电影信息时出错: {e}")
            return None


    def parse_page(self, html_content, page_num):
        """解析单个页面"""
        if not html_content:
            print(f"页面内容为空，无法解析第{page_num}页")
            return
        
        try:
            tree=etree.HTML(html_content)
            movie_elements=tree.xpath('.//div[@class="item"]')
            if not movie_elements:
                print(f"第{page_num}页: 未找到电影元素")
                return

            page_movies=[]
            
            for movie_elem in movie_elements:
                movie_info=self.parse_movie_info(movie_elem)

                if movie_info:
                    page_movies.append(movie_info)
                    print(f"  爬取成功: {movie_info['电影名称']} (排名: {movie_info['排名']})")

            print(f"第{page_num}页: 成功爬取 {len(page_movies)} 部电影")
            return page_movies

        
        except Exception as e:
            print(f"解析第{page_num}页时出错: {e}")
            return []

    
    def save_to_csv(self, filename="douban_top250.csv"):
        """保存数据到CSV文件"""
        if not self.movies:
            print("没有数据可保存")
            return False
        
        try:
            fieldnames = [
            '排名', '电影名称', '英文名/别名', '评分',
            '评分人数', '简介', '导演演员', '国家/年份', '类型', '详情链接'
        ]   
            
            with open(filename, 'w', newline='', encoding='utf-8-sig') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                # 写入表头
                writer.writeheader()
                
                # 写入数据
                for movie in self.movies:
                    writer.writerow(movie)
            
            print(f"\n数据已保存到: {filename}")
            print(f"共保存 {len(self.movies)} 部电影信息")
            return True
            
        except Exception as e:
            print(f"保存CSV文件时出错: {e}")
            return False   


    def run(self):
            """运行爬虫"""
            print("豆瓣电影Top250爬虫开始运行...")
            print("="*60)
            
            # 获取所有页面URL
            page_urls = self.get_page_urls()
            print(f"总共需要爬取 {len(page_urls)} 页")
            
            # 逐页爬取
            for page_num, url in enumerate(page_urls, 1):
                print(f"\n正在爬取第 {page_num} 页: {url}")
                
                # 获取页面内容
                html_content = self.get_page_content(url)
                if not html_content:
                    print(f"第 {page_num} 页获取失败，跳过...")
                    continue
                
                # 解析页面
                page_movies = self.parse_page(html_content, page_num)
                
                if page_movies:
                    self.movies.extend(page_movies)
                    print(f"第 {page_num} 页完成，已累计爬取 {len(self.movies)} 部电影")
                else:
                    print(f"第 {page_num} 页解析失败或没有数据")
                
                # 页面间延迟
                if page_num < len(page_urls):
                    delay = random.uniform(2, 5)
                    print(f"等待 {delay:.1f} 秒后继续...")
                    time.sleep(delay)
            
            # 显示统计信息
            #self.display_summary()
            
            # 保存数据
            if self.movies:
                self.save_to_csv()
                print("\n爬取完成!")
                return True
            else:
                print("\n爬取失败，没有获取到数据")
                return False


def main():
    """主函数"""
    print("豆瓣电影Top250爬虫")
    print("="*60)
    
    # 创建爬虫实例
    crawler = DoubanMovieCrawler()
    
    # 运行爬虫
    try:
        success = crawler.run()
        
        if success:
            print("\n操作选项:")
            print("1. 查看前10部电影")
            print("2. 按评分排序查看")
            print("3. 退出")
            
            while True:
                choice = input("\n请选择操作 (1-3): ").strip()
                
                if choice == "1":
                    print("\n前10部电影:")
                    for i, movie in enumerate(crawler.movies[:10], 1):
                        print(f"{i}. {movie['电影名称']} - {movie['评分']}分")
                
                elif choice == "2":
                    # 按评分排序
                    sorted_movies = sorted(crawler.movies, 
                                          key=lambda x: float(x['评分']), 
                                          reverse=True)
                    print("\n按评分排序:")
                    for i, movie in enumerate(sorted_movies[:10], 1):
                        print(f"{i}. {movie['电影名称']} - {movie['评分']}分")
                
                elif choice == "3":
                    print("程序退出")
                    break
                
                else:
                    print("无效选择，请重新输入")
    
    except KeyboardInterrupt:
        print("\n\n用户中断程序")
    except Exception as e:
        print(f"\n程序运行出错: {e}")


if __name__ == "__main__":
    main()
    