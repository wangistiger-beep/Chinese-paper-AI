"""
小小白向导 Agent

为没有论文写作经验的研究者生成分步引导问题列表。
6组问题、覆盖从选题到授权的完整决策链路。
"""

import logging

logger = logging.getLogger(__name__)


class BeginnerGuideAgent:
    """小小白问答向导：生成结构化问题，翻译用户简单回答"""

    def get_questionnaire(self) -> list[dict]:
        """
        生成完整的6组引导问题

        Returns:
            list[dict]: 每组包含 group_id, group_title, questions[]
            每个问题: {id, question_text, explanation, type, options, allow_uncertain}
        """
        return [
            self._group_1_basic_direction(),
            self._group_2_research_subjects(),
            self._group_3_data_condition(),
            self._group_4_submission_target(),
            self._group_5_content_constraints(),
            self._group_6_autopilot_authorization(),
        ]

    def _group_1_basic_direction(self) -> dict:
        """第1组：论文基本方向（3题）"""
        return {
            "group_id": "g1_basic_direction",
            "group_title": "论文基本方向",
            "questions": [
                {
                    "id": "q1_1",
                    "question_text": "你大概想写什么方向的研究论文？",
                    "explanation": "别担心，不需要特别精确，说说你脑海中的大致方向就好。比如'关于AI在教育里的应用'、'乡村振兴'、'双碳政策'等。",
                    "type": "text",
                    "options": [],
                    "allow_uncertain": True,
                },
                {
                    "id": "q1_2",
                    "question_text": "你希望通过这篇论文解决什么问题？",
                    "explanation": "学术论文的核心是'解决问题'。哪怕你现在说不清楚，给个大概方向就行，我们后面会帮你提炼。",
                    "type": "text",
                    "options": [],
                    "allow_uncertain": True,
                },
                {
                    "id": "q1_3",
                    "question_text": "你的学科背景是什么？",
                    "explanation": "这会帮助我们推荐合适的期刊和写作风格。",
                    "type": "choice",
                    "options": [
                        {"label": "教育学", "value": "education", "description": "含高等教育、职业教育、基础教育等"},
                        {"label": "管理学", "value": "management", "description": "含工商管理、公共管理等"},
                        {"label": "经济学", "value": "economics", "description": "含理论经济、应用经济等"},
                        {"label": "工学/理学", "value": "engineering_science", "description": "含计算机、机械、数学等"},
                        {"label": "人文社科", "value": "humanities", "description": "含文学、法学、社会学等"},
                        {"label": "医学/农学", "value": "medical_agriculture", "description": "含临床医学、农学等"},
                        {"label": "其他/不确定", "value": "other", "description": ""},
                    ],
                    "allow_uncertain": True,
                },
            ],
        }

    def _group_2_research_subjects(self) -> dict:
        """第2组：研究对象（3题）"""
        return {
            "group_id": "g2_research_subjects",
            "group_title": "研究对象",
            "questions": [
                {
                    "id": "q2_1",
                    "question_text": "你打算研究谁？或研究什么具体对象？",
                    "explanation": "比如'高职院校的大二学生'、'某企业的数字化转型过程'、'京津冀地区的空气质量'。越具体，论文越好写。",
                    "type": "text",
                    "options": [],
                    "allow_uncertain": True,
                },
                {
                    "id": "q2_2",
                    "question_text": "这个研究对象的范围有多大？",
                    "explanation": "是单个案例（如一所学校）、几个案例比较、还是大范围的统计调查？",
                    "type": "choice",
                    "options": [
                        {"label": "单个案例/单位", "value": "single_case", "description": "深入研究一个人、一个组织或一件事"},
                        {"label": "多个案例比较", "value": "multi_case", "description": "2-5个案例的横向比较"},
                        {"label": "区域/行业范围", "value": "regional", "description": "某个地区或行业整体情况"},
                        {"label": "全国/大范围", "value": "national", "description": "全国性调查或大数据分析"},
                        {"label": "不确定", "value": "uncertain", "description": ""},
                    ],
                    "allow_uncertain": True,
                },
                {
                    "id": "q2_3",
                    "question_text": "这个研究方向是否已经有较多前人研究？",
                    "explanation": "有助于判断你的创新空间。热门领域竞争激烈但资料多，冷门领域容易出彩但难度大。",
                    "type": "choice",
                    "options": [
                        {"label": "热门方向，文献很多", "value": "hot", "description": ""},
                        {"label": "有一定研究，但不拥挤", "value": "moderate", "description": ""},
                        {"label": "比较冷门，文献较少", "value": "cold", "description": ""},
                        {"label": "我不太清楚", "value": "unknown", "description": ""},
                    ],
                    "allow_uncertain": True,
                },
            ],
        }

    def _group_3_data_condition(self) -> dict:
        """第3组：数据条件（3题）"""
        return {
            "group_id": "g3_data_condition",
            "group_title": "数据与研究条件",
            "questions": [
                {
                    "id": "q3_1",
                    "question_text": "你是否已经拥有或可以获取到研究数据？",
                    "explanation": "这是最关键的问题之一！有数据可以写实证论文，没数据也有没数据的写法，不用担心。",
                    "type": "choice",
                    "options": [
                        {"label": "有现成数据", "value": "have_data", "description": "手头已有调查问卷、实验数据、统计数据等"},
                        {"label": "可以收集数据", "value": "can_collect", "description": "有时间发问卷、做访谈、做实验"},
                        {"label": "只能用公开数据", "value": "public_data", "description": "年鉴、统计公报、上市公司年报等"},
                        {"label": "暂时没有数据", "value": "no_data", "description": "目前没有任何数据来源"},
                    ],
                    "allow_uncertain": False,
                },
                {
                    "id": "q3_2",
                    "question_text": "你大概有多长时间来完成这篇论文？",
                    "explanation": "不同论文类型需要的时间差异很大。实证研究一般需要2-3个月，文献综述可能1个月就能完成。",
                    "type": "choice",
                    "options": [
                        {"label": "很急，1个月内", "value": "urgent_1month", "description": ""},
                        {"label": "正常，1-3个月", "value": "normal_3months", "description": ""},
                        {"label": "充裕，3-6个月", "value": "ample_6months", "description": ""},
                        {"label": "不着急，半年以上", "value": "relaxed", "description": ""},
                    ],
                    "allow_uncertain": False,
                },
                {
                    "id": "q3_3",
                    "question_text": "你是否有经费或团队支持？",
                    "explanation": "决定了你能采用的研究方法复杂程度。没有经费也能写出好论文，我们会给出对应方案。",
                    "type": "choice",
                    "options": [
                        {"label": "有课题经费支持", "value": "funded", "description": ""},
                        {"label": "有团队/合作者", "value": "team", "description": ""},
                        {"label": "独立完成，无经费", "value": "independent", "description": ""},
                    ],
                    "allow_uncertain": False,
                },
            ],
        }

    def _group_4_submission_target(self) -> dict:
        """第4组：投稿目标（2题）"""
        return {
            "group_id": "g4_submission_target",
            "group_title": "投稿目标",
            "questions": [
                {
                    "id": "q4_1",
                    "question_text": "你打算投到什么级别的期刊？",
                    "explanation": "不同级别期刊对论文质量、字数、创新性的要求差异很大。核心期刊可能需要更长的研究周期。",
                    "type": "choice",
                    "options": [
                        {"label": "CSSCI/北大核心", "value": "top_core", "description": "中文顶级期刊，要求高"},
                        {"label": "CSSCI扩展版/普通核心", "value": "mid_core", "description": "有一定要求但不极端"},
                        {"label": "普通学报/省级期刊", "value": "general", "description": "相对容易发表"},
                        {"label": "暂时没有目标", "value": "no_target", "description": "先写出来再考虑"},
                    ],
                    "allow_uncertain": True,
                },
                {
                    "id": "q4_2",
                    "question_text": "是否有目标期刊的具体要求？",
                    "explanation": "比如某个期刊要求10000字以内、需要英文摘要、图表数量限制等。如果不知道，可以不填。",
                    "type": "text",
                    "options": [],
                    "allow_uncertain": True,
                },
            ],
        }

    def _group_5_content_constraints(self) -> dict:
        """第5组：内容约束（3题）"""
        return {
            "group_id": "g5_content_constraints",
            "group_title": "内容约束与偏好",
            "questions": [
                {
                    "id": "q5_1",
                    "question_text": "对论文字数有要求吗？",
                    "explanation": "一般中文期刊论文字数在6000-15000字之间。如果没有具体要求，我们会根据论文类型推荐合适字数。",
                    "type": "choice",
                    "options": [
                        {"label": "5000-8000字（短篇）", "value": "short", "description": ""},
                        {"label": "8000-12000字（标准）", "value": "standard", "description": ""},
                        {"label": "12000-20000字（长篇）", "value": "long", "description": ""},
                        {"label": "没有具体限制", "value": "no_limit", "description": ""},
                    ],
                    "allow_uncertain": True,
                },
                {
                    "id": "q5_2",
                    "question_text": "这篇论文是否有特定的用途？",
                    "explanation": "不同用途对论文的要求差异很大。",
                    "type": "choice",
                    "options": [
                        {"label": "职称评审", "value": "title_evaluation", "description": "需要公开发表"},
                        {"label": "课题结项", "value": "project_conclusion", "description": "需要符合课题要求"},
                        {"label": "学位要求", "value": "degree_requirement", "description": "需满足学位论文标准"},
                        {"label": "个人学术积累", "value": "personal", "description": "自由探索"},
                        {"label": "其他/不确定", "value": "other", "description": ""},
                    ],
                    "allow_uncertain": True,
                },
                {
                    "id": "q5_3",
                    "question_text": "是否有必须引用的文献、必须使用的理论框架？",
                    "explanation": "比如导师要求必须使用某个理论框架分析，或需要引用某些经典文献。没有的话可以跳过。",
                    "type": "text",
                    "options": [],
                    "allow_uncertain": True,
                },
            ],
        }

    def _group_6_autopilot_authorization(self) -> dict:
        """第6组：自动写作授权（1题）"""
        return {
            "group_id": "g6_autopilot",
            "group_title": "自动写作授权",
            "questions": [
                {
                    "id": "q6_1",
                    "question_text": "是否允许我们根据你的回答自动生成论文初稿？",
                    "explanation": "选择'是'后，系统会根据你的所有回答自动：判断论文类型→生成大纲→检索文献→撰写正文→润色→审稿。你可以在任何环节暂停检查和修改。",
                    "type": "choice",
                    "options": [
                        {"label": "是，请自动生成初稿", "value": "yes_autopilot", "description": "启用自动驾驶模式"},
                        {"label": "否，让我逐步确认每一步", "value": "no_stepwise", "description": "手动控制每个环节"},
                    ],
                    "allow_uncertain": False,
                },
            ],
        }

    def translate_answer(self, question_id: str, raw_answer: str) -> str:
        """
        将用户的简单回答翻译成系统可理解的标准化表述

        Args:
            question_id: 问题ID
            raw_answer: 用户的原始回答

        Returns:
            标准化表述文本
        """
        translations = {
            "q1_3": {
                "education": "研究者具有教育学背景，研究对象和视角倾向于教育领域",
                "management": "研究者具有管理学背景，倾向于组织管理、战略等视角",
                "economics": "研究者具有经济学背景，倾向于数据分析与模型构建",
                "engineering_science": "研究者具有工学/理学背景，倾向于技术应用与实证分析",
                "humanities": "研究者具有人文社科背景，倾向于理论分析与案例研究",
                "medical_agriculture": "研究者具有医学/农学背景，倾向于实验设计与效果评估",
                "other": "研究者学科背景未明确",
            },
            "q2_2": {
                "single_case": "研究对象为单个案例/单位，适合案例研究或深度质性分析",
                "multi_case": "研究对象为多个案例比较，适合多案例研究或比较分析",
                "regional": "研究对象为区域/行业层面，适合抽样调查或面板数据分析",
                "national": "研究对象为全国/大范围，适合大规模数据统计分析",
                "uncertain": "研究对象范围待确定",
            },
            "q3_1": {
                "have_data": "研究者已拥有现成研究数据，具备开展实证研究的基本条件",
                "can_collect": "研究者有能力在一段时间内收集新数据",
                "public_data": "研究者将使用公开二手数据进行分析，数据可获得性有限",
                "no_data": "研究者目前无数据来源，建议优先考虑理论分析或文献综述类研究",
            },
            "q3_2": {
                "urgent_1month": "时间紧迫（1个月内），建议选择写作周期短的论文类型",
                "normal_3months": "时间正常（1-3个月），可选择大多数论文类型",
                "ample_6months": "时间充裕（3-6个月），可进行实证研究等较复杂的论文类型",
                "relaxed": "时间非常充裕（半年以上），可开展任何类型的研究",
            },
            "q4_1": {
                "top_core": "目标期刊为CSSCI/北大核心，对论文创新性和规范性要求最高",
                "mid_core": "目标期刊为CSSCI扩展版/普通核心，有一定学术要求",
                "general": "目标期刊为普通学报/省级期刊，发表难度相对较低",
                "no_target": "投稿目标暂不明确",
            },
            "q5_1": {
                "short": "论文字数目标5000-8000字",
                "standard": "论文字数目标8000-12000字（标准长度）",
                "long": "论文字数目标12000-20000字（较长篇幅）",
                "no_limit": "论文字数无具体限制",
            },
            "q5_2": {
                "title_evaluation": "论文用于职称评审，需要确保正式发表",
                "project_conclusion": "论文用于课题结项，需要符合课题研究计划",
                "degree_requirement": "论文用于学位要求，需满足学位论文学术标准",
                "personal": "论文用于个人学术积累，写作方向灵活",
                "other": "论文用途未明确",
            },
            "q6_1": {
                "yes_autopilot": "用户同意使用自动驾驶模式，由系统自动完成论文初稿",
                "no_stepwise": "用户希望逐步手动确认每个写作环节",
            },
        }

        group_map = translations.get(question_id, {})
        if group_map:
            return group_map.get(raw_answer, raw_answer)
        return raw_answer