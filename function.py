# %%
import os
import numpy as np
from utils.logger import setup_logger
import utils.vector_db as vector_db

import logging
import Levenshtein
import re
from tqdm import tqdm_notebook as tqdm
from collections import defaultdict, Counter

import nltk
from nltk.stem import WordNetLemmatizer
from nltk.corpus import stopwords, wordnet
from nltk.tokenize import word_tokenize
from nltk.stem import WordNetLemmatizer

lemmatizer = WordNetLemmatizer()
import jieba

from pathlib import Path
from tqdm import tqdm_notebook as tqdm

from sentence_transformers import SentenceTransformer

from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.metrics.pairwise import cosine_similarity
import hashlib
import matplotlib.pyplot as plt
from functools import wraps
import time
from openai import OpenAI
import json
import ast
nltk.download('punkt_tab')
os.environ['KMP_DUPLICATE_LIB_OK'] = 'True'  # 注意：某些来源使用 'TRUE'，但 'True' 是Python布尔值字符串表示

# %%
os.environ["OPENAI_API_KEY"] = "sk-a052c1aeafaf4533ab7807ce2eeef184"
DEFAULT_MODEL = "qwen3-vl-32b-thinking"
DATA_PATH = "data/cc_document"
OUTPUT_PATH = "./output/test_data2"
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'

API_KEY = "sk-a052c1aeafaf4533ab7807ce2eeef184"
BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"

if not os.path.exists(DATA_PATH): exit(0)
if not os.path.exists(OUTPUT_PATH): os.makedirs(OUTPUT_PATH)

logging.basicConfig(level=logging.INFO)
for handler in logging.root.handlers[:]:
    logging.root.removeHandler(handler)

log_file_path = f'{OUTPUT_PATH}/LKD-KGC.log'
logger = setup_logger('logger', log_file_path, overwrite=True)

embed_model = SentenceTransformer(r'C:\Users\admin\Downloads\KAD-KGC-DA17\paraphrase-multilingual-MiniLM-L12-v2')

# 解决限流问题
def traffic_limit(max_qpm, max_qps):
    def decorator(func):
        qps_stack = []
        qpm_stack = []

        @wraps(func)
        def wrapper(*args, **kwargs):
            now = time.time()
            while qps_stack and now - qps_stack[0] > 1:
                qps_stack.pop(0)
            while qpm_stack and now - qpm_stack[0] > 60:
                qpm_stack.pop(0)

                # 检查当前调用是否超过了限制
            if len(qps_stack) >= max_qps:
                print("waiting for QPS control")
                time.sleep(1.1)
            if len(qpm_stack) >= max_qpm:
                try:
                    sleep_time = qpm_stack[0] + 60 - time.time() + 5
                    print(f"waiting for QPM Control: {sleep_time}s")
                    time.sleep(sleep_time)
                except:
                    time.sleep(60)

            qps_stack.append(time.time())
            qpm_stack.append(time.time())
            return func(*args, **kwargs)

        return wrapper

    return decorator


# rewrite this function to access your own LLM
@traffic_limit(10, 1)
def request_model(prompt, context=None, model=DEFAULT_MODEL):
    # 初始化OpenAI客户端
    client = OpenAI(
        api_key=API_KEY,
        base_url=BASE_URL
    )
    msgs = [{"role": "system",
             "content": "Please strictly follow the user’s required output format, and answer in Chinese"},
            {"role": "user", "content": prompt}]

    if context is not None:
        context += msgs
        msgs = context
    answer_content = ""  # 定义完整回复
    # 创建聊天完成请求
    completion = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=msgs,
        stream=False
    )

    # 如果chunk.choices为空，则打印usage
    if not completion.choices:
        print("\nUsage:")
        print(completion.usage)
        return None

    else:
        answer_content = completion.choices[0].message.content
        print(answer_content)
        return answer_content


# %%


nltk.download('punkt_tab')


###util functions
def lsdir(dir_path):
    dir_subs = os.listdir(dir_path)
    return [item for item in dir_subs if not item.startswith('.')]


def count_file_num(KB_dir):
    total_files = 0
    for dirpath, dirnames, filenames in os.walk(KB_dir):
        dirnames[:] = [d for d in dirnames if not d.startswith('.')]
        total_files += len(filenames)
    return total_files


def check_key_existence(KB_dir, json_dir):
    json_file = load_dict_from_file(json_dir)
    for dirpath, dirnames, filenames in os.walk(KB_dir):
        dirnames[:] = [d for d in dirnames if not d.startswith('.')]
        for fname in filenames:
            file_path = os.path.join(dirpath, fname)
            if os.path.abspath(file_path) not in json_file.keys(): print(file_path)
    return


def find_best_match(a_element, b_list):
    best_match = None
    best_similarity = -1
    for b_element in b_list:
        distance = Levenshtein.distance(a_element, b_element)
        similarity = 1 - (distance / max(len(a_element), len(b_element)))

        if similarity > best_similarity:
            best_similarity = similarity
            best_match = b_element

    return best_match


def save_dict_to_file(data_dict, file_path):
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data_dict, f, ensure_ascii=False, indent=4)


def load_dict_from_file(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def parse_model_resp(resp_type):
    def decorator(func):
        def wrapper(*args, **kwargs):
            resp = func(*args, **kwargs)

            def extract_formatted_data(text):
                try:
                    sections = text.split('###')
                except:
                    raise

                if len(sections) < 2:
                    return ""

                    # raise ZeroDivisionError

                formatted_text = sections[1].replace('\\n', '').replace('\n', '').replace('\r', '')
                formatted_text = formatted_text.replace("\\", "")
                formatted_text = formatted_text.replace("“", "\"").replace("”", "\"").replace("：", ":").replace("，",
                                                                                                                ",").replace(
                    "；", ";").replace(";\"", "\"")
                token_count = len(word_tokenize(formatted_text))
                if token_count > 3000:  return ""
                # print(formatted_text)
                if resp_type == "list":
                    try:
                        def ensure_list_quotes(input_str):
                            input_str = input_str.strip()[1:-1]
                            elements = [element.strip() for element in input_str.split(',')]

                            quoted_elements = [
                                element if (element.startswith('"') and element.endswith('"')) or \
                                           (element.startswith("'") and element.endswith("'"))
                                else f'"{element}"'
                                for element in elements
                            ]

                            result = '[' + ','.join(quoted_elements) + ']'
                            return result
                        list = ensure_list_quotes(formatted_text)
                        result = ast.literal_eval(list)
                        return result
                    except (SyntaxError, ValueError) as e:
                        logger.error("Error parsing model response:", e, formatted_text)
                        raise

                elif resp_type == "str":
                    return formatted_text.replace("\"", "").replace("\'", "")

                elif resp_type == "original_str":
                    print(formatted_text, "formatted_text")
                    return formatted_text

                elif resp_type == "dict":
                    try:
                        # print(formatted_text)
                        # formatted_text =  re.sub(r'^"(.*)"$', r'\'\1\'', formatted_text)
                        result = ast.literal_eval(formatted_text)
                        return result
                    except Exception as e:
                        logger.error("Error parsing model response:", e, formatted_text)
                        raise

            # 调用内部函数并返回结果
            parsed_response = extract_formatted_data(resp)
            return parsed_response

        return wrapper

    return decorator


# bottom-up summary

@parse_model_resp(resp_type="original_str")
def summarize_no_ref(path, history):
    prompt = ""
    print("summarize_no_ref:")
    print(path)
    if os.path.isfile(path):
        title = os.path.basename(path)
        with open(path, "r", errors='ignore') as f:
            doc_content = f.read()
            # doc_content = "\n".join(line for line in doc_content.splitlines() if line.strip() != "")

        prompt = f"""
            ----------------任务要求-------------------

            用一句话简要总结输入文档的内容。

            ----------------当前输入文档-------------------

            Title: {title}
            Content: {doc_content}

            ---------------输出格式要求--------------------

            返回的字符串必须以###开头和结尾.注意，且字符串中必须不能包含单引号或双引号,格式如下：
            ###
            摘要内容
            ###
        """
    elif os.path.isdir(path):
        dirname = os.path.basename(path)
        sub_summaries = ""
        for entry in os.listdir(path):
            if entry.startswith(".") or entry.startswith("__"): continue
            entry_path = os.path.abspath(os.path.join(path, entry))
            sub_summaries += f"""
                Name: {entry}
                Content: {history[entry_path]}

            """
        prompt = f"""
            ----------------任务要求-------------------

            给定一个名为 {dirname}的目录及其文档或子目录的摘要，用一句话简要总结该目录的内容

            ----------------文档/子目录摘要------------------

            {sub_summaries}

            ---------------输出格式要求--------------------

            返回的字符串必须以 ###开头和结尾，且字符串中不得包含单引号或双引号。格式如下：
            ###
            摘要内容
            ###
        """
    # print(prompt)
    resp = request_model(prompt)
    print(path, resp)
    return resp


# post-order traverse directory tree
def summarize_dir_bottom_up(root_dir):
    summaries = {}
    root_dir = os.path.abspath(root_dir)
    for entry in os.listdir(root_dir):
        if entry.startswith(".") or entry.startswith("__"): continue
        entry_path = os.path.join(root_dir, entry)
        if os.path.isfile(entry_path):
            summaries[entry_path] = summarize_no_ref(entry_path, summaries)
        elif os.path.isdir(entry_path):
            summaries.update(summarize_dir_bottom_up(entry_path))
    summaries[root_dir] = summarize_no_ref(root_dir, summaries)
    return summaries


@parse_model_resp(resp_type="list")
def sort_dir(dir_path, bottom_up_summaries, context=None):
    sub_summaries = ""
    for entry in os.listdir(dir_path):
        if entry.startswith(".") or entry.startswith("__"): continue
        entry_path = os.path.abspath(os.path.join(dir_path, entry))
        sub_summaries += f"""
            Name: {entry}
            Content: {bottom_up_summaries[entry_path]}

        """
    prompt = f"""
    ----------------Task Requirements-------------------
    Here is a dicectory called <{os.path.basename(dir_path)}>, which descripts: <{bottom_up_summaries[os.path.abspath(dir_path)]}>.
    It has some directories or documents, along with their summaries.
    If you need to read these documents in sequence to build a knowledge graph, and when processing subsequent documents, you can refer to the previous ones, what order do you think would best utilize the existing knowledge?
    Note: If there is only one document, return the original document as is. If there are multiple documents, you should prioritize reading summary or overview documents first, followed by documents that provide background knowledge, and finally documents that involve specific contents.
    If there is historical dialogue context, you need to consider why the previous responses in the conversation were incorrect and then answer according to the requirements.

    ----------------Summaries of documents/subdirectories------------------

    {sub_summaries}

    ---------------Output Format Requirements--------------------
    Provide your reasoning process and return the following format with priorities sorted from highest to lowest, marked by ###:
    Note only the list should be marked by ###, but not the reasoning process.
    ###
    [Returned priority list]
    ###
    Example output format:
    ###['A','B']###
    """
    resp = request_model(prompt, context)
    return resp


def refine_subnames(base, dir_subs):
    true_subnames = os.listdir(base)

    def replace_with_best_matches(A, B):
        replaced_list = [find_best_match(a, B) for a in A]
        return replaced_list

    return replace_with_best_matches(dir_subs, true_subnames)


# ref_sums: {path: sum, }
def summarize_with_ref(doc_path, vecDB_path, max_context=20):
    title = os.path.basename(doc_path)
    with open(doc_path, "r", encoding="utf-8") as f:
        doc_content = f.read()
        # doc_content = "\n".join(line for line in doc_content.splitlines() if line.strip() != "")

    if not os.path.exists(vecDB_path):
        ref_sums = []
    else:
        ref_sums = vector_db.query(doc_content, max_context, embed_model, vecDB_path)

    ref_context = ""
    for i, ref in enumerate(ref_sums):
        # print(ref_path)
        ref_context += f"{i + 1}. {ref} \n"

    prompt = f"""
    ----------------任务要求-------------------

    简要总结当前输入文档的内容，使用与输入文本相同的语言作答。

    ----------------当前输入文档-------------------

    标题: {title}

    内容: {doc_content}

    ---------------输出格式要求--------------------

    返回一个总结输入文档内容的字符串，且字符串中不得包含单引号或双引号。

    ---------------背景知识-------------------
    输入文档位于以下文档的子目录中，文档中提及的所有实体均处于此背景知识的上下文中。该背景知识可能包括领域介绍、术语定义、操作方法等。请在总结输入文档时考虑此背景知识。请注意，您应总结的是当前的输入文档，并参考背景知识，而非将背景知识本身视作主要文档。
    背景知识：
    {ref_context}
    """
    return request_model(prompt)


def summarize_dir_up_down(KB_dir, bottom_up_summaries, save_dir, max_context=20):
    total_files = 0
    accessed_files = 0
    for dirpath, dirnames, filenames in os.walk(KB_dir):
        dirnames[:] = [d for d in dirnames if not d.startswith('.')]
        total_files += len(filenames)

    docs_summary = {}
    vecDB_path = os.path.join(os.path.dirname(save_dir), "summary_faiss_index.bin")
    if os.path.exists(vecDB_path): os.remove(vecDB_path)
    vecDB_dir = os.path.dirname(vecDB_path)
    if not os.path.exists(vecDB_dir):
        os.makedirs(vecDB_dir)

    def do_summarize(base_dir, filetype=".txt"):
        nonlocal accessed_files

        def equal_to_list(ele, lst):
            if not isinstance(ele, list):
                return False

            return all(ele.count(x) == lst.count(x) for x in set(lst))

        if lsdir(base_dir) == []: return
        print("\n-------------------")
        print(f"base dir: {base_dir}")
        sort_context = []
        dir_subs = sort_dir(base_dir, bottom_up_summaries, sort_context)

        max_retry = 5
        while not (equal_to_list(dir_subs, lsdir(base_dir))) and max_retry > 0:
            logger.error(f"invalid sorted directory: {dir_subs}, retry...")
            dir_subs = sort_dir(base_dir, bottom_up_summaries, sort_context)
            print(f"newly sorted dir: {dir_subs}")
            dir_subs = refine_subnames(base_dir, dir_subs)
            print(f"refined sorted dir: {dir_subs}")
            max_retry -= 1

        if not (equal_to_list(dir_subs, lsdir(base_dir))):
            logger.error(f"sorting failed: {base_dir}")
            return

        print(f"final sorted dir: {dir_subs}")
        for sub in dir_subs:
            abs_path = os.path.abspath(os.path.join(base_dir, sub))
            print(abs_path)
            if not os.path.exists(abs_path):
                # logger.error(f"invalid path：{abs_path}")
                continue

            if os.path.isfile(abs_path) and abs_path.endswith(filetype):
                try:
                    # print(abs_path)
                    # print(f"ref_docs: {[os.path.basename(docname) for docname in docs_summary.keys()]}")
                    single_doc_summary = summarize_with_ref(abs_path, vecDB_path, max_context)
                    print(single_doc_summary)
                    docs_summary[abs_path] = single_doc_summary
                    # 写入向量数据库
                    vector_db.index_text(single_doc_summary,
                                         f"title：{os.path.basename(abs_path)}， content : {single_doc_summary}",
                                         embed_model, vecDB_path)
                    accessed_files += 1
                    print(f"{accessed_files}/{total_files}")
                except:
                    # logger.error(f"error processing {abs_path}")
                    print(f"error processing {abs_path}")
                    continue
            elif os.path.isdir(abs_path):
                do_summarize(abs_path)
        return

    do_summarize(KB_dir)
    save_dict_to_file(docs_summary, save_dir)
    # os.remove(vecDB_path)
    print("done")
    return docs_summary

def kmeans_clust(tags_with_weight, weighted=False, visualize=False):
    def find_origin_tag(embed, tags, embeddings):
        cosine_similarities = cosine_similarity([embed], embeddings)[0]
        # print(embed.shape, embeddings.shape, cosine_similarities.shape)
        most_similar_index = np.argmax(cosine_similarities)
        origin_tag = tags[most_similar_index]
        return origin_tag

    if weighted:
        tags = list(tags_with_weight.keys())
        # weights = log_norm(list(tags_with_weight.values()))
        weights = list(tags_with_weight.values())
        # print(weights)

    else:
        tags = tags_with_weight
        weights = None

    embeddings = embed_model.encode(tags)

    silhouette_scores = []
    distinct_tags_num = len(set(tags))
    max_clusters = min(100, distinct_tags_num)
    print("max_clusters")
    print(max_clusters)

    for n_clusters in range(2, max_clusters - 1):
        kmeans = KMeans(n_clusters=n_clusters, random_state=42)
        kmeans.fit(embeddings, sample_weight=weights)

        if len(set(kmeans.labels_)) > 1:
            score = silhouette_score(embeddings, kmeans.labels_)
            silhouette_scores.append(score)
        else:
            silhouette_scores.append(-1)
            # print(silhouette_scores)
    print(f"silhouette_scores: {silhouette_scores}")
    best_n_clusters = np.argmax(silhouette_scores) + 2
    best_score = silhouette_scores[best_n_clusters - 2]

    print(f"best cluster number: {best_n_clusters} (Silhouette Coefficient: {best_score:.3f})")

    # best_n_clusters = 4
    kmeans_best = KMeans(n_clusters=best_n_clusters, random_state=42)
    y_kmeans = kmeans_best.fit_predict(embeddings, sample_weight=weights)

    cluster_centers = kmeans_best.cluster_centers_

    clusters_info = []

    for i in range(best_n_clusters):
        indices = np.where(kmeans_best.labels_ == i)[0]

        cluster_vectors = embeddings[indices]
        cluster_tags = []
        for vec in cluster_vectors:
            cluster_tags.append(find_origin_tag(vec, tags, embeddings))

        center_vector = kmeans_best.cluster_centers_[i]
        center_tag = find_origin_tag(center_vector, tags, embeddings)

        clusters_info.append({
            'vectors': cluster_vectors,
            "all_tags": cluster_tags,
            'center_vector': center_vector,
            "center_tag": center_tag
        })

    if visualize:
        pca = PCA(n_components=2)
        embeddings_pca = pca.fit_transform(embeddings)

        plt.figure(figsize=(10, 6))

        scatter = plt.scatter(embeddings_pca[:, 0], embeddings_pca[:, 1],
                              c=y_kmeans, s=100, cmap='viridis', alpha=0.7, label='Cluster Labels')

        centers_pca = pca.transform(kmeans.cluster_centers_)
        # plt.scatter(centers_pca[:, 0], centers_pca[:, 1], c='red', s=200, alpha=0.75, marker='X', label='Cluster Centers')

        cbar = plt.colorbar(scatter)
        cbar.set_label('Cluster Label')

        plt.title('KMeans Clustering Visualization of Embeddings')
        plt.xlabel('Principal Component 1')
        plt.ylabel('Principal Component 2')
        plt.legend()
        plt.grid()
        plt.show()

    return clusters_info


def filter_tags(input_list, min_times=2):
    # input_list = [lemmatizer.lemmatize(word.lower(), pos='n')  for word in input_list]
    count = Counter(input_list)
    merged_list = [item for item in count if count[item] >= min_times]
    print(f"tags number:{len(merged_list)}")
    return merged_list


def split_tags(merged_list, group_size=10):
    return [merged_list[i:i + group_size] for i in range(0, len(merged_list), group_size)]


# docs_sum: {doc_path:summary, }
# return: [entity_tag, ]
def extract_entity_tags(doc_path, docs_sum):
    doc_path = os.path.abspath(doc_path)
    doc_summary = docs_sum[doc_path]
    with open(doc_path, "r") as f:
        doc_content = f.read()
        # doc_content = "\n".join(line for line in doc_content.splitlines() if line.strip() != "")
    doc_title = os.path.basename(doc_path)
    doc_info = (doc_title, doc_summary, doc_content)
    context = []

    @parse_model_resp(resp_type="list")
    def parse_list(prompt, context):
        return request_model(prompt, context)

    @parse_model_resp(resp_type="str")
    def parse_str(prompt, context):
        return request_model(prompt, context)

    entity_extraction_prompt = f"""
        ----------------任务要求-------------------
        接下来，将提供一段文本及其摘要。您需要参考摘要和文本内容，对文本中有意义的实体进行分类。请注意，您只需返回摘要中出现的实体类型名称，而非具体的实体名，且实体类型的数量应尽可能精简。每个实体类型应以单数形式表示，且首字母大写
        ---------------输出格式要求--------------------
        返回一个包含所有类别名称的列表，格式如下：列表需用###标记包裹，且每个类型应为用单引号标注的字符串，格式如下：
        ###
        [返回的类型列表]
        ###
        ---------------当前输入--------------------
        当前输入文本摘要：
        《{doc_info[0]}》 : {doc_info[1]}

        当前输入文本内容：
        {doc_info[2]}
        """

    print(entity_extraction_prompt)

    max_try = 10
    first_try = True
    while max_try > 0:
        try:
            if first_try:
                first_try = False
                entity_types = parse_list(entity_extraction_prompt, context)
            else:
                entity_types = parse_list(format_error_prompt, context)
            assert isinstance(entity_types, list)
            return list(set(entity_types))
        except Exception as err:
            err_msg = f"err: {err}"
            logger.error(err_msg)
            format_error_prompt = f"""
                返回的对象不符合格式要求，在解析返回内容时遇到问题：{err_msg}。

                Please check and correct the previous return result. The requirements are as follows:

                返回的对象不符合格式要求，在解析返回内容时遇到问题：{err_msg}。
                请检查并更正先前的返回结果。要求如下：
                返回格式必须是一个列表对象，其开头和结尾均用 ###标记，其中每个元素都是一个用单引号标记的字符串，并且元素字符串内部不允许包含引号。实体类型应具有意义且简洁。
                请继续修改返回对象的格式，使其满足上述格式要求，即一个包含所有类名的列表，并且该列表的开头和结尾用 ###标记。

                请注意，您只需提供更正后的结果，无需提供过程或代码               
                """
            print(f"error: {err_msg}, retry")
            max_try -= 1

    print("exceed max retry, return []")
    return []


# return: {doc_path:[entity_type, ], }
def extract_KB_entity_tags(KB_dir, docs_sum):
    KB_schema = {}

    total_files = 0
    accessed_files = 0
    for dirpath, dirnames, filenames in os.walk(KB_dir):
        dirnames[:] = [d for d in dirnames if not d.startswith('.')]
        total_files += len(filenames)

    for root, dirs, files in os.walk(KB_dir):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for file in files:
            try:
                doc_path = os.path.abspath(os.path.join(root, file))
                print(doc_path)
                doc_entity_tags = extract_entity_tags(doc_path, docs_sum)
                KB_schema[doc_path] = doc_entity_tags
                accessed_files += 1
                print(f"{accessed_files}/{total_files}")
            except Exception as err:
                logger.error(f"error processing {doc_path}")
                print(err)
                continue
    return KB_schema


# tag_schema: json {path:[tag, ], }
# return:[{tag:definition， }, ]
def comment_KB_entity_tag(tag_schema, ref_summary_path, ref_num=20, min_times=2):
    @parse_model_resp(resp_type="str")
    def ask_comment(prompt):
        return request_model(prompt)

    @parse_model_resp(resp_type="dict")
    def refine_tags(context):
        refine_prompt = """
            检查并更正先前的返回结果。要求如下
            
            注意背景知识，并在提供的背景知识语境下考虑各类别所代表的含义，以提高描述的针对性，避免过于宽泛。
            合并含义相同或存在明确包含关系的实体。对于存在明确包含关系的实体A和B（例如A包含B），将它们合并为更广泛的类别A。例如，"server"和"http server"应合并为"server"。
            返回格式必须是一个JSON对象，其开头和结尾用###标记。该JSON对象中的键和值都必须使用双引号括起来。每个键是一个类别名称，值是该类别的定义。但是，在键和值字符串内部，或者JSON对象本身周围，不应有额外的引号。            """
        return request_model(refine_prompt, context)

    full_entity_schema = []
    tags = []
    processed_clusters = 0
    for doc in tag_schema:
        entity_tags = tag_schema[doc]
        for tag in entity_tags:
            tags.append(tag)

    if count_file_num(DATA_PATH) > 50: min_times = 5
    tags = filter_tags(tags, min_times)
    print(tags)

    clusters_info = kmeans_clust(tags, False, False)
    for cluster in clusters_info:
        print(f"{processed_clusters + 1}/{len(clusters_info)}")
        processed_clusters += 1
        cluster_tag_groups = split_tags(cluster["all_tags"], 3)
        print(cluster_tag_groups)
        for cluster_tags in cluster_tag_groups:
            ref_sums = vector_db.query(str(cluster_tags), ref_num, embed_model, ref_summary_path)
            ref_context = ""
            for i, ref in enumerate(ref_sums):
                # print(ref_path)
                ref_context += f"{i + 1}. {ref} \n"

            extraction_prompt = f"""
                ---------------------------------任务要求----------------------------------
                存在一系列实体类型。首先，纠正所有拼写错误；随后，将含义相同或具有明确包含关系的类型替换为一个通用术语，并用一句话简要定义每个合并后的类型。
                定义时，请确保尽可能结合背景知识，以提高描述的针对性，避免定义过于宽泛。
                对于存在明确包含关系的实体类型A和B（例如A包含B），应将其合并为更广泛的类型A。例如，“server”和“http server”应合并为“server”。
                输入的实体类型如下：
                {cluster_tags}

                -----------------------------------输出格式要求------------------------------------

                返回一个JSON对象，包含所有合并后的类别定义，格式如下。注意：键和值均需使用单引号标注，且键和值字符串内部不得包含任何引号。JSON对象需以###开头和结尾，并遵循以下格式（请仅参考示例格式，勿将示例视为输入）：                
                ###
                {{"实体类型": "描述与定义"}}
                ###

                -----------------------------------示例输入------------------------------------
                ['Receiver', 'Header', 'Message', 'Series', 'Protocol'] 

                -----------------------------------示例输出------------------------------------
                ###{{'Receiver': 'Prometheus生态中用于接收和处理传入指标或告警的组件，通常是监控或告警系统的一部分。', 'Header': '数据包或消息中的元数据部分，包含控制信息，用于管理Prometheus中指标或告警的传输和处理。', 'Message': 'Prometheus中的通信单元，包含指标、告警或其他数据，在导出器、服务器和AlertManager等组件之间传输。', 'Series': 'Prometheus中的时间戳数据点序列，表示用于监控和分析的时间序列，通常与指标和标签维度相关联。', 'Protocol': 'Prometheus中规定数据格式和传输的一组规则和约定，如暴露格式或远程写入协议，确保组件间可靠高效的通信。'}}###
                -----------------------------------背景知识-----------------------------------

                这些实体类型属于同一系统，存在相关文档可能包含领域介绍、术语定义、操作方法等内容。请利用所有可用文档对每个类型进行合并，并简要定义和描述：                {ref_context}
            """

            # print(cluster_tags, "\n")

            try:
                origin_resp = ask_comment(extraction_prompt)
                context = [
                    {
                        "role": "user",
                        "content": extraction_prompt
                    },
                    {
                        "role": "assistant",
                        "content": origin_resp
                    }]
                refined_resp = refine_tags(context)
                full_entity_schema.append(refined_resp)
                print(refined_resp)

            except Exception as err:
                print(err)
                break
    return full_entity_schema


# return: {tag:[entities]}
def extract_entity_full_schema(entity_schema, doc_path, docs_sum):
    with open(doc_path, "r") as f:
        doc_content = f.read().replace('"', " ").replace('“', " ").replace('”', " ")

    doc_path = os.path.abspath(doc_path)
    doc_summary = docs_sum[doc_path].replace('"', " ").replace('“', " ").replace('”', " ")
    with open(doc_path, "r") as f:
        doc_content = "\n".join(line for line in doc_content.splitlines() if line.strip() != "")

    doc_title = os.path.basename(doc_path)

    # doc_info = (doc_title, doc_summary, doc_content)

    @parse_model_resp(resp_type="original_str")
    def refine_entities_1(prompt, context):
        return request_model(prompt, context)

    @parse_model_resp(resp_type="dict")
    def refine_entities_2(prompt, context):
        return request_model(prompt, context)

    extraction_prompt = f"""
        这是一份文档，请结合具体内容，根据实体类型从文档中提取有意义的实体，并说明理由
        
                要求：
        1.注意阅读文档摘要，思考摘要如何概括文档中的实体。
        2.实体应尽可能具体，避免过于抽象或宽泛，且数量需足够丰富。
        3.确保提取的实体确实存在于提供的文本（详细内容）中，而非实体类型描述里。
        4.所有提取的实体均需为单数形式且字母大写。
        5.以 JSON 格式返回，键和值均用双引号包裹。每个键为类型名称，值包含该类型的实体，实体间用分号（;）分隔。键和值的字符串内部不允许出现双引号。
        6.确保提取的实体与原文一致：若原文为中文，实体以中文表述；若原文为英文，实体以英文表述。

        请在返回的 JSON 对象首尾添加 ### 标记，格式如下。注意仅参考示例格式，无需将示例视为输入：  
           ###
           {{"EntityType1": "Entity1;Entity2;",  }}
           ###

        文档摘要:
        {{
        {doc_summary}
        }}  

        详细内容:
        {{
        {doc_content}
        }}  

        --------实体类型描述-------------
        以下是所有可能的实体类型及其描述，请仅提取可归入以下类型的实体；若不存在此类实体，返回空字典。注意，仅能从上述文档中提取实体，不得从实体类型描述中提取。        {{
        {entity_schema}
        }}  
    """

    context = []

    origin_resp = request_model(extraction_prompt, context)

    refine_prompt_1 = """
            检查并修正之前的分类结果，要求如下：
            1.注意阅读文档摘要，思考摘要如何概括文档中的实体。
            2.确保提取的实体确实存在于提供的文本中，而非来自实体类型描述，删除不存在的实体。
            3.检查是否有遗漏的实体，若有则将其补充到返回的 JSON 对象中。
            4.所有实体均需为单数形式且字母大写。
            5.返回格式必须是首尾标注 ### 的 JSON 对象，键和值均用双引号标记。每个键为类型名称，值由该类型下的实体组成，同类型实体间用分号（;）分隔，不同类型间用逗号（,）分隔。注意，键和值的字符串内部不允许出现双引号和括号。
            6.确保提取的实体与原文一致：若原文为中文，实体以中文表述；若原文为英文，实体以英文表述。
        """

    refined_resp1 = refine_entities_1(refine_prompt_1, context)
    print(refined_resp1)

    format_refine_context = []
    max_try = 10
    res = {}
    while max_try > 0:
        try:
            doc_entities = ast.literal_eval(refined_resp1)
            for tag, entities in doc_entities.items():
                if entities.strip() == "": continue
                entities_list = (entities.replace("；", ";")).split(";")
                entities_list = [item for item in entities_list if (item in doc_content or item.lower() in doc_content)]
                if not entities_list: continue
                print(f"{tag}: {entities_list}")
                res[tag] = entities_list
            return res
        except Exception as err:
            err_msg = f"err: {err}"
            logger.error(err_msg)
            format_error_prompt = f"""
                以下对象是从字符串中解析得到的：{refined_resp1}
                解析发现该对象不符合格式要求。返回格式必须是首尾标注 ### 的 JSON 对象，键和值均用双引号包裹。每个键为类型名称，值代表该类型下的实体，不同实体间用分号（;）分隔，不同类型间用逗号（,）分隔。键和值的字符串内部不允许出现双引号和括号。
                请继续修改该对象的格式，使其满足上述格式要求。
                注意：仅需提供修正后的结果，无需包含任何过程或代码。    
                """
            refined_resp1 = refine_entities_1(format_error_prompt, format_refine_context)
            print(f"error: {err_msg}, retry")
            max_try -= 1

    print("exceed max retry, return {}")
    return {}


# entity_schema: [{tag: comment,}, ]
# return: {doc_path:{tag:[entity,], }, }
def extract_KB_entities(entity_schema_path, docs_sum_path):
    docs_sum = load_dict_from_file(docs_sum_path)
    print(docs_sum)
    entity_schema = load_dict_from_file(entity_schema_path)
    print(entity_schema)

    doc_num = len(docs_sum)
    processed_doc = 0

    all_entities = {}

    for doc_path in docs_sum.keys():
        all_entities[doc_path] = {}
        try:
            doc_entities = extract_entity_full_schema(entity_schema, doc_path, docs_sum)
            all_entities[doc_path] = doc_entities
            print(f"{processed_doc + 1}/{doc_num}: {doc_path} succeed")
        except Exception as err:
            print(f"{processed_doc + 1}/{doc_num}: {err} processing {doc_path}")
            continue

        processed_doc += 1
        # break
    return all_entities


###triple extraction

def split_text(content, chunk_size, lang="eng"):
    # sunfire, prometheus按行分割
    chunks = content.strip().split(".")
    chunks = [chunk.strip() for chunk in chunks]

    output_chunks = []
    current_chunk = []
    current_tokens = 0

    for part in chunks:
        if part == "": continue
        if lang == "eng":
            tokens = word_tokenize(part)
        elif lang == "chn":
            tokens = jieba.lcut(part)
        else:
            return
        token_count = len(tokens)

        if current_tokens + token_count <= chunk_size:
            current_chunk.append(part.strip())
            current_tokens += token_count
        else:
            if current_chunk:
                output_chunks.append('\n'.join(current_chunk))
            current_chunk = [part.strip()]
            current_tokens = token_count

    if current_chunk:
        output_chunks.append('\n'.join(current_chunk))
    return output_chunks


# entity_list: {tag:[entiies], }
# return: [entiies, ]
def filter_entity_by_text(entity_list, text, with_tag=False, entity_schema={}):
    result = []
    entity_schema = {k: v for d in entity_schema for k, v in d.items()}

    for key, value_list in entity_list.items():
        found_strings = set()

        for string in value_list:
            if string in text or string.lower() in text:
                found_strings.add(string)

        if found_strings:
            if with_tag:
                for entity in found_strings:
                    try:
                        result.append((entity, key, entity_schema[key]))
                    except:
                        continue
            else:
                result.extend(list(found_strings))
    return set(result)


# entity_schema:[{entity_type: entities}, ]
# entity_list: (tag:[entiies], )
# return: [(s:s_type, p, o:o_type), ]
def extract_triple(entity_schema, entity_list, doc_path, chunk_size=200):
    entity_tags = list(set(key for item in entity_schema for key in item.keys()))
    with open(doc_path, "r") as f:
        doc_content = f.read().replace('"', " ").replace('“', " ").replace('”', " ")

    doc_path = os.path.abspath(doc_path)

    @parse_model_resp(resp_type="original_str")
    def refine_entities(prompt, context, model="default"):
        if model == "default":
            return request_model(prompt, context)
        else:
            return request_model(prompt, context, model=model)

    triples = []
    chunks = split_text(doc_content, chunk_size, lang="eng")
    for idx, text_chunk in enumerate(chunks):
        print(f"chunk: {idx + 1} / {len(chunks)}")
        print(f"{doc_path}, chunk {idx}, \n content: \n{text_chunk}")
        existing_entities = filter_entity_by_text(entity_list, text_chunk, False)
        print(f"existing_entities: {existing_entities}")
        if existing_entities == {}: continue
        extraction_prompt = f"""
            文档如下:

            {{
            {text_chunk}
            }}

            从该文档中提取的实体如下：

            {{
            {existing_entities}
            }}

            基于原文，你认为哪些实体之间存在清晰且有意义的关联？请按以下要求提供它们之间的关系：
            1.采用列表（元组）格式，每个元组以三元组（主语 - 关系 - 宾语）形式呈现。所有实体和关系均需为单数形式，且首字母大写。
            2.元组中的主语和宾语必须来自上述提供的实体。
            3.关系类型需多样化，并尽可能增加关系元组的数量。
            4.三元组需体现具体、明确且有意义的关联，不得包含 “与...相关” 等模糊关系。
            5.关系内容（谓语）需简洁明了，用最少的词汇表达语义关联。
                        """

        context = []

        origin_resp = request_model(extraction_prompt, context)
        if origin_resp is None: continue

        format_refine_prompt = f"""
                针对刚才提到的列表对象（其每个元素均为表示关系的元组），需按以下条件检查并修正，之后返回修正结果：
                1.元组中所有实体和关系均需为单数形式，且首字母大写。
                2.元组保留以下格式：（"主语实体"，"关系"，"宾语实体"）。
                3.元组中的每个元素两端均需标注双引号 "，不得有其他引号；元素内部及元组之间不得出现引号，若元素内部有引号需删除。
                4.返回首尾标注 ###（三个 #符号）的列表对象，确保列表仅含一级方括号 []，且无其他额外内容。格式如下：###[("主语实体", "关系", "宾语实体"),]###。注意，元组内为需你填充的内容。
                    """

        try:
            refined_resp2 = refine_entities(format_refine_prompt, context)
        except:
            continue

        # print(refined_resp2)
        max_try = 3
        while max_try > 0:
            try:
                refined_resp2 = refined_resp2.replace("）", ")").replace("（", "(").replace("：", ":").replace("，", ",")
                ret = ast.literal_eval(refined_resp2)
                assert isinstance(ret, list)
                triples.extend(ret)
                print(ret)
                break
            except Exception as err:
                max_try -= 1
                err_msg = f"err: {err} at {doc_path} chunk {idx}"
                logger.error(err_msg)
                format_error_prompt = f"""
                    From the returned content above, parsed out the following object: {refined_resp2}
                    An error occurred while using ast.literal_eval to parse the returned object: {err_msg}

                    Continue to modify the format of the object so that it meets the requirements of the above format and can be correctly parsed by ast.literal_eval.
                    Note that you only need to provide the corrected result and mark it with three # symbols formatted like ###reutrned object###.

                    Typical errors that may occur:
                    1.Pay attention to whether each element in the tuple has double quotes; if so, they must be removed.
                    2.Instead of using colons to separate entities and types, bracketed tags are incorrectly used
                    3.Each tuple can only have 3 elements. The entity type and entity must be in the same element of the tuple (i.e., within the same string) and separated by a colon. It must conform to the format ("subject entity type:subject entity", "relationship content", "object entity type:object entity"). If the type and entity are found in different strings, they need to be combined into one.   
                    4.The returned object may not be marked with ###
                    5.Entities may miss type annotations, you need to label their types as required above, while keeping the subject-verb-object order unchanged."""

                try:
                    refined_resp2 = refine_entities(format_error_prompt, context)
                except:
                    print("resp parsing error")
                    continue
                print(f"error: {err_msg}, retry")
                if max_try == 0: print("exceed max retry, continue")

    print(f"triples:\n {triples}")

    return triples


# all_entities: {doc_path: {entity_tag: [entitiy, ], }, }
def extract_KB_triples(entity_list_path, entity_schema_path, chunk_size=200):
    all_entities = load_dict_from_file(entity_list_path)
    entity_schema = load_dict_from_file(entity_schema_path)
    # print(all_entities)

    doc_num = len(all_entities)
    processed_doc = 0

    all_triples = {}

    for doc_path in all_entities.keys():
        print(f"{processed_doc + 1}/{doc_num}: {doc_path}")
        processed_doc += 1

        entity_list = all_entities[doc_path]
        if entity_list == {}: continue
        doc_triples = extract_triple(entity_schema, entity_list, doc_path, chunk_size=chunk_size)
        all_triples[doc_path] = doc_triples
        # break
    return all_triples



# %%
@parse_model_resp(resp_type="str")
def eval_triples(prompt, context, model):
    return request_model(prompt, context, model=model)


# batch_size: 一次判断几个triple
def eval_wo_GT(triples_path, batch_size=10):
    all_triples = load_dict_from_file(triples_path)

    true_triples = 0
    evaled_triples = 0
    doc_num = len(all_triples)
    processed_doc = 0

    for doc_path, doc_triples in all_triples.items():
        doc_true_triples = 0
        doc_num_triples = len(doc_triples)
        if not doc_triples: continue
        print(f"{processed_doc + 1}/{doc_num}: {doc_path}")
        print(f"{processed_doc + 1}/{doc_num}: {doc_path}")
        with open(doc_path, "r") as f:
            doc_content = f.read().replace('"', " ").replace('“', " ").replace('”', " ")

        doc_triples = [doc_triples[i:i + batch_size] for i in range(0, len(doc_triples), batch_size)]
        for idx, chunk in enumerate(doc_triples):
            print(f"chunk: {idx + 1} / {len(doc_triples)}")
            print(f"chunk: {idx + 1} / {len(doc_triples)}")
            eval_prompt = f"""
                Given a text and up to {batch_size} triples. Each triple consists of (subject, predicate, object). A triple is considered correct if the relationship it represents aligns with the original text.
                Analyze the correctness of each triple based on the provided text, count the number of valid triples, and return a number marked with ### before and after it (e.g., ###5###) to indicate the count.

                Text:
                {{
                {doc_content}
                }}

                Triples:
                {{
                {chunk} 
                }}
                """
            context = []
            max_try = 10
            first_try = True
            while max_try > 0:
                try:
                    if first_try:
                        first_try = False
                        refined_resp = eval_triples(eval_prompt, context, model=DEFAULT_MODEL).strip()
                    assert (refined_resp.isdigit() and int(refined_resp) <= batch_size)
                    true_triples += int(refined_resp)
                    doc_true_triples += int(refined_resp)
                    evaled_triples += len(chunk)
                    break
                except Exception as err:
                    err_msg = f"err: {err}"
                    logger.error(err_msg)
                    format_error_prompt = f"""
                        An error occurred while parsing the returned content using ast.literal_eval: {err_msg}.
                        Continue adjusting the format of the returned object to meet the specified requirements, ensuring the correct number of tuples are marked with ### before and after.
                        Note: Provide only the corrected result, without explanations or code."""
                    refined_resp = eval_triples(format_error_prompt, context, model=DEFAULT_MODEL).strip()
                    print(f"error: {err_msg}, retry")
                    max_try -= 1
                    if max_try == 0: print("exceed max retry, continue")

        processed_doc += 1
        print(f"doc true_triples: {doc_true_triples}/{doc_num_triples}")
        print(f"doc true_triples: {doc_true_triples}/{doc_num_triples}")

    precision = true_triples / evaled_triples
    recall_number = true_triples
    avg_recall_num = recall_number / processed_doc
    return {"precision": precision, "recall_number": recall_number, "avg_recall_num": avg_recall_num}


# eval_res = eval_wo_GT(f"{OUTPUT_PATH}/all_triples.json", 10)

# print(eval_res)