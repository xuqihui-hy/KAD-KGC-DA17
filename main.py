# %%
import os

from function import summarize_dir_bottom_up, summarize_dir_up_down, load_dict_from_file, comment_KB_entity_tag, \
    save_dict_to_file, extract_KB_entity_tags, extract_KB_entities, extract_KB_triples, eval_wo_GT
from utils.logger import setup_logger

import logging
from nltk.stem import WordNetLemmatizer

lemmatizer = WordNetLemmatizer()

from sentence_transformers import SentenceTransformer

import time


# %%
DATA_PATH = "data/cc_document"
OUTPUT_PATH = "./output/test_data2"
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'

if not os.path.exists(DATA_PATH): exit(0)
if not os.path.exists(OUTPUT_PATH): os.makedirs(OUTPUT_PATH)

logging.basicConfig(level=logging.INFO)
for handler in logging.root.handlers[:]:
    logging.root.removeHandler(handler)

log_file_path = f'{OUTPUT_PATH}/LKD-KGC.log'
logger = setup_logger('logger', log_file_path, overwrite=True)

embed_model = SentenceTransformer(r'C:\Users\admin\Downloads\KAD-KGC-DA17\paraphrase-multilingual-MiniLM-L12-v2')

# 第一阶段：文档摘要生成 (Document Summarization Phase)
# 采用自底向上(bottom-up)的方法生成文档摘要 [8](@ref)
# bottom_up_summaries={'D:\Project\KAD-KGC-DA17\data\cc_document': 'cc_document目录包含公共类Common的变量操作和实体显隐性工具说明,以及查询类Query的实体属性查询函数及示例', 'D:\Project\KAD-KGC-DA17\data\cc_document\公共类Common': ' 该目录包含创建、删除变量和批量设置实体显隐性的工具使用说明。 ', 'D:\Project\KAD-KGC-DA17\data\cc_document\公共类Common\创建变量.txt': '该文档说明了使用create-variable工具创建变量的参数要求和示例。', 'D:\Project\KAD-KGC-DA17\data\cc_document\公共类Common\删除变量.txt': '该文档介绍了使用 delete-variable 工具删除变量的方法,包括参数 variableName 的输入要求和代码示例。', 'D:\Project\KAD-KGC-DA17\data\cc_document\公共类Common\批量设置实体显隐性.txt': '该文档简要说明了如何使用set-entitiesvisible函数批量设置实体的显隐性,包括获取实体ID的方法和参数要求。', 'D:\Project\KAD-KGC-DA17\data\cc_document\查询类Query': '该目录提供了查询实体属性的多个函数文档,包括查询平行边、点与实体相交和边端点的方法及示例。', 'D:\Project\KAD-KGC-DA17\data\cc_document\查询类Query\查询某个实体上与特定线平行的所有边.txt': '该文档介绍了使用getParaEdgeIdsByEdgeId函数查询实体上与特定线平行的所有边的方法,包括参数要求和代码示例。', 'D:\Project\KAD-KGC-DA17\data\cc_document\查询类Query\查询点是否与实体相交.txt': '该文档介绍了使用CrownCAD的getElementPointIntersect函数查询点与实体是否相交的方法,包括参数要求、代码示例和结果说明。', 'D:\Project\KAD-KGC-DA17\data\cc_document\查询类Query\查询边的两个端点.txt': '该文档介绍了使用getVIdByEId函数查询已创建边的两个端点ID的方法和示例。'}
# 生成底层文档摘要
bottom_up_summaries = summarize_dir_bottom_up(DATA_PATH)

# 基于底层摘要生成顶层摘要，形成层次化摘要结构
summarize_dir_up_down(DATA_PATH, bottom_up_summaries, f"{OUTPUT_PATH}/docs_summary.json", 10)
#
# # 第二阶段：实体识别与标注 (Entity Recognition and Tagging Phase)
# # 从文档摘要中提取实体标签 [8](@ref)
#
# # 短暂延迟确保文件写入完成
# time.sleep(3)
# # 加载文档摘要
# docs_sum = load_dict_from_file(f"{OUTPUT_PATH}/docs_summary.json")
# # 提取知识库实体标签（按文档分组）
# entity_tags = extract_KB_entity_tags(DATA_PATH, docs_sum)
# # 保存实体标签到文件
# save_dict_to_file(entity_tags, f"{OUTPUT_PATH}/entity_tags_bydoc.json")
#
# # 加载实体标签并生成完整的实体模式注释
# entity_tags = load_dict_from_file(f"{OUTPUT_PATH}/entity_tags_bydoc.json")
# # 对实体标签进行注释和丰富，生成完整的实体模式
# full_entity_schema = comment_KB_entity_tag(entity_tags, f"{OUTPUT_PATH}/summary_faiss_index.bin", min_times=2)
# # 写入文件
# save_dict_to_file(full_entity_schema, f"{OUTPUT_PATH}/full_entity_schema.json")
#
# # 第三阶段：实体抽取 (Entity Extraction Phase)
# # 从完整实体模式中提取所有实体 [8](@ref)
#
# # 提取所有知识库实体
# all_entities = extract_KB_entities(f"{OUTPUT_PATH}/full_entity_schema.json", f"{OUTPUT_PATH}/docs_summary.json")
# # 保存实体列表
# save_dict_to_file(all_entities, f"{OUTPUT_PATH}/all_entities.json")
# # 记录实体数量（用于调试和监控）
# len(load_dict_from_file(f"{OUTPUT_PATH}/all_entities.json"))
#
# # 第四阶段：关系三元组抽取 (Relationship Triple Extraction Phase)
# # 从实体中抽取关系三元组，构建知识图谱 [8](@ref)
#
# # 设置处理块大小，控制每次处理的实体数量
# CHUNK_SIZE = 200
# # 抽取实体之间的关系，形成三元组（主语-谓语-宾语）
# all_triples = extract_KB_triples(f"{OUTPUT_PATH}/all_entities.json", f"{OUTPUT_PATH}/full_entity_schema.json",
#                                  chunk_size=CHUNK_SIZE)
# # 保存所有三元组
# save_dict_to_file(all_triples, f"{OUTPUT_PATH}/all_triples.json")
#
# # 第五阶段：无监督评估 (Unsupervised Evaluation Phase)
# # 在没有真实标注数据的情况下评估知识图谱质量 [8](@ref)
#
# # 执行无监督评估，评估生成的三元组质量
# eval_res = eval_wo_GT(f"{OUTPUT_PATH}/all_triples.json", 10)
#
# eval_res