export interface SampleDraft {
  id: string;
  title: string;
  focus: string;
  essay: string;
}

export const SAMPLE_DRAFTS: SampleDraft[] = [
  {
    id: "classic-chinglish",
    title: "範例 1｜經典中式英文四連錯（快測）",
    focus: "Although...but、第三人稱單數 SVA、many + 複數名詞",
    essay: "Although he go to school, but there is many student.",
  },
  {
    id: "education-task2",
    title: "範例 2｜IELTS 教育議題草稿",
    focus: "Because...so 冗餘連接詞、主謂一致、可數名詞複數",
    essay:
      "Because university tuition continues to rise rapidly, so many student face heavy financial pressure. Although online courses provide flexible schedules, but a student still need face-to-face guidance from experienced professors.",
  },
  {
    id: "urban-tech-task2",
    title: "範例 3｜科技與城市生活草稿",
    focus: "學術詞彙搭配與主謂一致綜合練習",
    essay:
      "Although artificial intelligence bring significant convenience to modern workplaces, but there is many problem regarding data privacy. Because governments lack strict regulations, so citizens worry about personal information.",
  },
];
