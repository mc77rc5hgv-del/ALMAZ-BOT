// Тестовые данные Этапа 2 (дизайн-прототип). НИКАКОГО реального API/пользователя здесь нет —
// это заглушка ровно по форме контракта из lib/types.ts, чтобы верстать экраны уже сейчас.
//
// Список предметов и разделов взят из реального аудита репозитория бота (Этап 1), а не выдуман:
// названия и структура разделов каждого предмета соответствуют тому, что уже есть в JSON-базах
// бота (tickets.json/questions.json, anatomy.json, physiology.json, operative_surgery.json,
// generated_courses/*.json) — см. отчёт Этапа 1. Сам ТЕКСТ уроков/вопросов ниже — заглушка
// (Lorem-подобный текст), поскольку это дизайн-прототип, а не перенос контента.

import type {
  AccessStatus,
  DashboardStats,
  MaterialDetail,
  SubjectDetail,
  SubjectSummary,
  TestQuestion,
  TestSummary,
  UserProfile,
} from "./types";

// Гость браузерного превью: без чужого имени, прогресса и подписки, чтобы публичная ссылка
// не выглядела как настоящий аккаунт.
export const mockUser: UserProfile = {
  id: 0,
  firstName: "Гость",
  lastName: null,
  username: null,
  photoUrl: null,
  referralCount: 0,
  referralCountThisMonth: 0,
};

export const mockDashboard: DashboardStats = {
  streakDays: 0,
  xp: 0,
  readinessPercent: 0,
  dailyGoalMinutes: 30,
  minutesLeftToday: 30,
};

export const mockSubjects: SubjectSummary[] = [
  // ---- 1 курс ----
  { id: "physics", title: "Физика", accent: "physics", tag: "", course: 1, readiness: 0, locked: false, hasAi: true },
  { id: "chemistry", title: "Химия", accent: "chemistry", tag: "", course: 1, readiness: 0, locked: false, hasAi: true },
  { id: "biology", title: "Биология", accent: "biology", tag: "", course: 1, readiness: 0, locked: false, hasAi: true },
  { id: "anatomy", title: "Анатомия", accent: "anatomy", tag: "", course: 1, readiness: 0, locked: false, hasAi: true },
  { id: "histology", title: "Гистология", accent: "histology", tag: "", course: 1, readiness: 0, locked: false, hasAi: true },
  { id: "latin", title: "Латинский язык", accent: "latin", tag: "", course: 1, readiness: 0, locked: false, hasAi: true },
  { id: "law", title: "Правоведение", accent: "law", tag: "", course: 1, readiness: 0, locked: false },
  // ---- 2 курс ----
  { id: "physiology", title: "Нормальная физиология", accent: "physiology", tag: "", course: 2, readiness: 0, locked: false, hasAi: true },
  { id: "operative_surgery", title: "Оперативная хирургия", accent: "operative-surgery", tag: "", course: 2, readiness: 0, locked: false, hasAi: true },
  { id: "biochemistry", title: "Биохимия", accent: "biochemistry", tag: "", course: 2, readiness: 0, locked: false, hasAi: true },
  { id: "pharmacology", title: "Фармакология", accent: "pharmacology", tag: "", course: 2, readiness: 0, locked: false, hasAi: true },
];

const subjectSections: Record<string, SubjectDetail["sections"]> = {
  physics: [
    { id: "test", title: "Тестовая часть", itemCount: 0, kind: "flat" },
    { id: "grade45", title: "Вопросы на 4/5", itemCount: 0, kind: "flat" },
    { id: "extra", title: "Доп. вопросы от преподавателей", itemCount: 0, kind: "flat" },
    { id: "tasks", title: "Задачи по темам", itemCount: 0, kind: "grouped" },
    { id: "task_tickets", title: "Билеты с задачами", itemCount: 0, kind: "grouped" },
    { id: "theory_tickets", title: "Билеты теоретической части", itemCount: 0, kind: "grouped" },
    { id: "test_tickets", title: "Тестовые билеты", itemCount: 0, kind: "grouped" },
  ],
  chemistry: [
    { id: "tests", title: "Тесты", itemCount: 313, kind: "grouped" },
    { id: "theory", title: "Теория", itemCount: 0, kind: "flat" },
    { id: "tasks", title: "Задачи", itemCount: 0, kind: "grouped" },
    { id: "labs", title: "Лабораторные", itemCount: 0, kind: "flat" },
    { id: "theory_tickets", title: "Билеты теории", itemCount: 0, kind: "grouped" },
    { id: "practice_tickets", title: "Билеты практики", itemCount: 0, kind: "flat" },
  ],
  biology: [
    { id: "tickets", title: "Билеты", itemCount: 0, kind: "grouped" },
    { id: "questions", title: "Вопросы", itemCount: 0, kind: "flat" },
  ],
  anatomy: [
    { id: "course", title: "Курс", itemCount: 0, kind: "grouped" },
  ],
  histology: [
    { id: "specimens", title: "Препараты", itemCount: 0, kind: "grouped" },
  ],
  latin: [
    { id: "latin_credit", title: "Зачёт", itemCount: 0 },
  ],
  law: [
    { id: "theory", title: "Теория государства и права", itemCount: 0, kind: "flat" },
    { id: "constitutional", title: "Конституционное право", itemCount: 0, kind: "flat" },
    { id: "civil", title: "Гражданское право", itemCount: 0, kind: "flat" },
    { id: "family", title: "Семейное право", itemCount: 0, kind: "flat" },
    { id: "labor", title: "Трудовое право", itemCount: 0, kind: "flat" },
    { id: "administrative", title: "Административное право", itemCount: 0, kind: "flat" },
    { id: "criminal", title: "Уголовное право", itemCount: 0, kind: "flat" },
    { id: "medical", title: "Медицинское право", itemCount: 0, kind: "flat" },
    { id: "international", title: "Международное право", itemCount: 0, kind: "flat" },
    { id: "social_norms", title: "Социальные нормы", itemCount: 0, kind: "flat" },
  ],
  physiology: [
    { id: "course", title: "Курс", itemCount: 0, kind: "flat" },
    { id: "boundary-controls", title: "Рубежные контроли", itemCount: 0, kind: "grouped" },
  ],
  operative_surgery: [
    { id: "volumes", title: "Тома", itemCount: 0, kind: "grouped" },
  ],
  biochemistry: [
    { id: "guide", title: "О практикуме и навигация", itemCount: 0, kind: "grouped" },
    { id: "foundations", title: "Занятия 1–6 · основы", itemCount: 0, kind: "grouped" },
    { id: "metabolism", title: "Занятия 7–10 · обмен веществ", itemCount: 0, kind: "grouped" },
    { id: "regulation", title: "Занятия 11–14 · регуляция", itemCount: 0, kind: "grouped" },
    { id: "clinical", title: "Занятия 15–19 · клиническая биохимия", itemCount: 0, kind: "grouped" },
    { id: "reference", title: "Приложения и литература", itemCount: 0, kind: "grouped" },
  ],
  pharmacology: [
    { id: "course", title: "Курс", itemCount: 0, kind: "grouped" },
    { id: "controls", title: "Контрольные", itemCount: 0, kind: "grouped" },
    { id: "credit", title: "Зачёт", itemCount: 0, kind: "grouped" },
    { id: "exam", title: "Экзамен", itemCount: 0, kind: "grouped" },
  ],
};

export function getSubjectDetail(subjectId: string): SubjectDetail | null {
  const summary = mockSubjects.find((s) => s.id === subjectId);
  if (!summary) return null;
  return { ...summary, sections: subjectSections[subjectId] ?? [] };
}

export function getMaterial(): MaterialDetail | null {
  return null;
}

export function getTestSummary(subjectId: string): TestSummary {
  return {
    id: `${subjectId}-quiz`,
    subjectId,
    title: "Тренировочный тест",
    questionCount: 0,
    timeLimitSeconds: null,
  };
}

export function getTestQuestions(): TestQuestion[] {
  return [];
}

/** Подписка — атрибут пользователя целиком, не конкретного предмета (см. Этап 1 аудита:
 * stats["subscriptions"][uid] хранит ОДНУ текущую подписку на человека) — отдельный мок,
 * не переиспользующий getAccessStatus(subjectId) один в один, чтобы не создавать иллюзию,
 * что у каждого предмета своя подписка. */
export const mockSubscriptionSummary: AccessStatus = {
  canOpenSubject: true,
  canDownload: false,
  canUseAi: false,
  aiRequestsLeft: 0,
  subscriptionExpiresAt: null,
  subscriptionTitle: null,
  lockedReason: "Открой мини-приложение из Telegram",
};

export function getAccessStatus(): AccessStatus {
  return mockSubscriptionSummary;
}
