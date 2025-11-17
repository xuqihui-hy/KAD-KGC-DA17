# %%
import os

from function import summarize_dir_bottom_up, summarize_dir_up_down


# %%
DATA_PATH = "data/cc_document"
OUTPUT_PATH = "./output/test_data2"
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'

# 生成底层文档摘要
bottom_up_summaries = summarize_dir_bottom_up(DATA_PATH)
# 基于底层摘要生成顶层摘要，形成层次化摘要结构
summarize_dir_up_down(DATA_PATH, bottom_up_summaries, f"{OUTPUT_PATH}/docs_summary.json", 10)
