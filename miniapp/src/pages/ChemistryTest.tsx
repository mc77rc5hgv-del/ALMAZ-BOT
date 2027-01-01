import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Check, ChevronLeft, ChevronRight, CircleAlert } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { Card } from "../components/Card";
import { Icon } from "../components/Icon";
import { ProgressBar } from "../components/ProgressBar";
import { Skeleton } from "../components/Skeleton";
import { StateMessage } from "../components/StateMessage";
import { TelegramContentGate } from "../components/TelegramContentGate";
import { ZoomableMicrograph, type MicrographHandle } from "../components/ZoomableMicrograph";
import { checkQuizAnswer, fetchGroup, fetchMaterial, hasContentSession } from "../lib/api";
import type { QuizAnswerResult } from "../lib/apiClient";
import { hapticImpact, useTelegramBackButton } from "../lib/telegram";
import styles from "./AnatomyExam.module.css";

const sectionPath = "/subjects/chemistry/sections/tests";
const questionKey = (id: string) => ["material", "chemistry", "tests", id];
const loadQuestion = (id: string) => fetchMaterial("chemistry", "tests", id);

type Answer = QuizAnswerResult & { selectedIndex: number };
type Attempt = { id: string; selectedIndex: number };

export function ChemistryTestPage({ groupId, firstId }: { groupId?: string; firstId?: string }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const figure = useRef<MicrographHandle>(null);
  const [attempts, setAttempts] = useState<Record<string, Attempt>>({});
  const [offset, setOffset] = useState<number | null>(null);
  const [answers, setAnswers] = useState<Record<string, Answer>>({});
  const [finished, setFinished] = useState(false);
  const hasSession = hasContentSession();
  const entryQuery = useQuery({
    queryKey: questionKey(firstId ?? ""),
    queryFn: () => loadQuestion(firstId!),
    enabled: hasSession && firstId !== undefined,
  });
  const activeGroup = groupId ?? entryQuery.data?.groupId;
  const groupQuery = useQuery({
    queryKey: ["group", "chemistry", "tests", activeGroup],
    queryFn: () => fetchGroup("chemistry", "tests", activeGroup!),
    enabled: hasSession && Boolean(activeGroup),
  });
  const group = groupQuery.data;
  const startId = firstId ?? group?.start_item_id;
  const position = offset ?? Math.max(0, group?.items.findIndex((item) => item.id === startId) ?? 0);
  const questionId = group?.items[position]?.id;
  const questionQuery = useQuery({
    queryKey: questionKey(questionId ?? ""),
    queryFn: () => loadQuestion(questionId!),
    enabled: hasSession && Boolean(questionId) && !finished,
  });
  const grade = useMutation({
    mutationFn: ({ questionId, attempt }: { questionId: string; attempt: Attempt }) =>
      checkQuizAnswer("chemistry", "tests", questionId, attempt.selectedIndex, attempt.id),
    onSuccess: (result, { questionId, attempt }) => {
      setAnswers((previous) => ({
        ...previous,
        [questionId]: { ...result, selectedIndex: attempt.selectedIndex },
      }));
      void queryClient.invalidateQueries({ queryKey: ["learning"] });
      hapticImpact(result.correct ? "light" : "heavy");
    },
  });

  useTelegramBackButton(() => {
    if (!figure.current?.closeFullscreen()) navigate(sectionPath);
  });

  function moveTo(index: number) {
    grade.reset();
    setOffset(index);
    window.scrollTo({ top: 0, behavior: "auto" });
  }

  function select(index: number) {
    if (!questionId || grade.isPending || answers[questionId]) return;
    const attempt = attempts[questionId] ?? { id: crypto.randomUUID(), selectedIndex: index };
    if (attempt.selectedIndex !== index) return;
    setAttempts((previous) => ({ ...previous, [questionId]: attempt }));
    grade.mutate({ questionId, attempt });
  }

  function restart() {
    setAttempts({});
    setAnswers({});
    setFinished(false);
    moveTo(0);
  }

  if (!hasSession) return <div className="screen"><TelegramContentGate /></div>;
  if (entryQuery.isLoading || groupQuery.isLoading || questionQuery.isLoading) {
    return <div className="screen"><Skeleton height={140} /><Skeleton height={240} /></div>;
  }
  if (!group || !questionId) {
    const error = entryQuery.error ?? groupQuery.error;
    return <div className="screen"><StateMessage title="Не удалось открыть тест" body={error?.message} /></div>;
  }

  const total = group.items.length;
  const graded = Object.values(answers);
  const right = graded.filter((answer) => answer.correct).length;
  const wrong = graded.length - right;

  if (finished) {
    return (
      <div className="screen">
        <Card className={styles.resultCard}>
          <div className={styles.resultHeading}><h1>Результат теста</h1></div>
          <p>{group.title}</p>
          <div className={styles.resultStats}>
            <div><strong>{right}</strong><span>Верно</span></div>
            <div><strong>{wrong}</strong><span>Ошибок</span></div>
            <div><strong>{total - graded.length}</strong><span>Без оценки</span></div>
          </div>
        </Card>
        <button type="button" className={styles.primaryButton} onClick={restart}>Пройти заново</button>
        <button type="button" className={styles.secondaryButton} onClick={() => navigate(sectionPath)}>К списку тестов</button>
      </div>
    );
  }

  const question = questionQuery.data;
  const quiz = question?.quiz;
  if (!question || !quiz?.prompt || !quiz.labels) {
    return <div className="screen"><StateMessage title="Не удалось загрузить вопрос" onRetry={() => questionQuery.refetch()} /></div>;
  }

  const answer = answers[questionId];
  const pending = attempts[questionId];
  const canAdvance = Boolean(answer || quiz.gradable === false);
  const last = position + 1 === total;
  const illustration = question.media?.[0];

  return (
    <div className={`screen ${styles.quizScreen} ${styles.chemistryQuiz}`}>
      <div className={styles.quizTop}>
        <div className={styles.quizMeta}><span>{group.title}</span><strong>{position + 1} / {total}</strong></div>
        <ProgressBar percent={(graded.length / total) * 100} color="var(--academic-blue)" label="Прогресс теста" />
        <div className={styles.liveStats}>
          <span><i className={styles.successDot} />Верно {right}</span>
          <span><i className={styles.dangerDot} />Ошибок {wrong}</span>
        </div>
        <nav className={styles.questionNavigation} aria-label="Навигация по вопросам">
          <button type="button" disabled={position === 0 || grade.isPending} onClick={() => moveTo(position - 1)}>
            <Icon icon={ChevronLeft} size={18} />Назад
          </button>
          <span>{question.title}</span>
          <button type="button" disabled={last || !canAdvance || grade.isPending} onClick={() => moveTo(position + 1)}>
            Вперёд<Icon icon={ChevronRight} size={18} />
          </button>
        </nav>
      </div>

      <Card className={styles.questionCard}><h1>{quiz.prompt}</h1></Card>
      {illustration && <ZoomableMicrograph key={questionId} src={illustration.url} alt={illustration.caption} ref={figure} />}

      <div className={styles.options} role="radiogroup" aria-label="Варианты ответа">
        {quiz.options.map((option, index) => {
          const label = quiz.labels![index];
          const selected = answer?.selectedIndex === index;
          const correct = answer?.correctIndices.includes(index);
          const incorrect = selected && !correct;
          const className = [
            styles.option,
            correct ? styles.optionCorrect : "",
            incorrect ? styles.optionWrong : "",
            answer && !selected && !correct ? styles.optionMuted : "",
          ].filter(Boolean).join(" ");
          return (
            <button key={label} type="button" role="radio" aria-checked={selected} className={className}
              disabled={Boolean(answer) || quiz.gradable === false || grade.isPending ||
                (pending !== undefined && pending.selectedIndex !== index)} onClick={() => select(index)}>
              <span className={styles.optionLetter}>{label}</span>
              <span>{option}</span>
              {correct && <Icon icon={Check} size={18} />}
              {incorrect && <Icon icon={CircleAlert} size={18} />}
            </button>
          );
        })}
      </div>

      {grade.isPending && <p className={styles.checkingText}>Проверяем ответ…</p>}
      {grade.isError && <p className={styles.errorText} role="alert">Ответ не проверен. Нажми выбранный вариант ещё раз.</p>}
      {quiz.gradable === false && <p className={styles.checkingText}>Ответ в источнике не отмечен.</p>}
      {answer && (
        <div role="status" className={`${styles.answerPanel} ${answer.correct ? styles.answerCorrect : styles.answerWrong}`}>
          <strong>{answer.correct ? "Верно" : "Неверно"}</strong>
        </div>
      )}
      {canAdvance && (
        <button type="button" className={styles.primaryButton} onClick={() => last ? setFinished(true) : moveTo(position + 1)}>
          {last ? "Показать результат" : "Следующий вопрос"}<Icon icon={ArrowRight} size={18} />
        </button>
      )}
      <button type="button" className={styles.secondaryButton} onClick={() => navigate(sectionPath)}>К списку тестов</button>
    </div>
  );
}
