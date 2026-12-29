import React, { useEffect, useState } from 'react';
import { Linking, Text, View } from 'react-native';
import type {
  ParentSvgGuidePageV1,
  ProgressiveStrokeGuideV1,
  SvgDocumentV1,
  SvgTopicStrokeGuideDraftV1,
} from '../../domain/svgGuide';
import { guideLearningRange } from '../../domain/svgGuide';
import { ButtonRow, Card, Notice, PrimaryButton, ScreenFrame, SecondaryButton, TextButton, palette } from '../components/ui';
import { pathQuestion } from '../components/pathQuestions';
import { narrationKey, useGuideNarration } from '../components/guideNarration';
import { ProgressiveSvgGuide } from '../components/ProgressiveSvgGuide';
import { GuideLearningCard } from '../components/GuideLearningCard';

type Props = {
  topic: string;
  subjectId?: string;
  packKey?: string;
  layout: ParentSvgGuidePageV1 | null;
  draft: SvgTopicStrokeGuideDraftV1 | null;
  audioSource?: (clipId: string) => Promise<{ uri: string; headers: Record<string, string> }>;
  photoSource?: (photoId: string) => Promise<{ uri: string; headers: Record<string, string> }>;
  videoSource?: (videoId: string) => Promise<{ uri: string; headers: Record<string, string> }>;
  catalogChecked: boolean;
  busy: boolean;
  error: string;
  onFindCatalog: () => void;
  onGenerateDraft: () => void;
  onSkip: () => void;
  onBack: () => void;
};

/** A new guide starts a new screen state, so no step carries over from the previous one. */
export function SketchGuideScreen(props: Props): React.JSX.Element {
  return <SketchGuideScreenBody key={props.draft?.request_id ?? 'no-draft'} {...props} />;
}

function SketchGuideScreenBody(props: Props): React.JSX.Element {
  const [stageIndex, setStageIndex] = useState(0);
  const [popupStage, setPopupStage] = useState<number | null>(null);
  const [selectedId, setSelectedId] = useState('');
  const [draftAccepted, setDraftAccepted] = useState(false);
  const items = props.layout?.items ?? [];
  const selected = items.find((item) => item.catalog_entry_id === selectedId) ?? items[0] ?? null;
  const guide = (props.draft?.guide ?? selected?.guide ?? null) as ProgressiveStrokeGuideV1 | null;
  const document = (props.draft?.document ?? selected?.document ?? null) as SvgDocumentV1 | null;
  const referenceDraft = props.draft?.contract === 'SvgTopicStrokeGuideSourceDraftV1'
    || props.draft?.contract === 'SvgTopicStrokeGuideConstructionDraftV1'
    ? props.draft
    : null;
  const referenceIllustration = referenceDraft?.reference_illustration;
  const sourceExactPathSequence = props.draft?.contract === 'SvgTopicStrokeGuideSourceDraftV1'
    && (
      props.draft.derivation.method === 'EXACT_SOURCE_PATH_SEQUENCE_V7'
      || props.draft.derivation.method === 'OPENMOJI_SOURCE_SHAPE_TO_PATH_V1'
      || props.draft.derivation.method === 'OPENCLIPART_SOURCE_CONTOUR_TO_DRAW_PATH_V1'
      || props.draft.derivation.method === 'QWEN_OPENCLIPART_SOURCE_PATH_SEQUENCE_V1'
    );
  const isDraft = props.draft !== null;
  const isRecipe = props.draft?.contract === 'SvgTopicStrokeGuideSourceDraftV1'
    && props.draft.derivation.method === 'AUTHORED_SHAPE_RECIPE_V1';
  const lesson = props.draft?.contract === 'SvgTopicStrokeGuideSourceDraftV1' ? props.draft.learning : null;
  const learning = lesson?.steps.length ? lesson : null;
  const stage = guide?.stages[stageIndex] ?? null;
  const stageCount = guide?.stages.length ?? 0;
  const { start, end } = guideLearningRange(stageIndex, stageCount, learning?.steps.length ?? 0);
  const guideValid = Boolean(
    document
    && (guide?.schema_version === 'SketchStrokeGuideV3' || guide?.schema_version === 'SvgTopicStrokeGuideV1')
    && stageCount >= 4
    && stageCount <= 8
    && stage
    && document.schema_version === 'SvgDocumentV1',
  );

  useEffect(() => {
    setStageIndex(0);
    setPopupStage(null);
    setSelectedId('');
    setDraftAccepted(false);
  }, [props.topic, props.layout, props.draft?.request_id]);

  const pathGuide = Boolean(props.packKey && isRecipe && guideValid);
  // A guide that carries voiced learning clips (FEAT-113) speaks with them, not with the device voice.
  const narration = useGuideNarration(pathGuide && !learning, narrationKey(
    props.subjectId,
    referenceDraft?.contract === 'SvgTopicStrokeGuideSourceDraftV1'
      ? referenceDraft.derivation.source_guide_sha256 : null,
    stage?.step_index,
  ));

  const title = props.draft?.guide.title_vi || selected?.title_vi || props.topic || 'Gợi ý nét vẽ';
  const showFinalReferenceAlongside = Boolean(!isRecipe && referenceIllustration && stageIndex === stageCount - 1);
  const referenceSource = referenceDraft?.reference_source ?? null;
  const stageLabel = stage?.part_ids
    .map((partId) => guide?.parts.find((part) => part.part_id === partId)?.label_vi)
    .filter((label): label is string => Boolean(label))
    .join(' · ');

  return (
    <ScreenFrame title="Gợi ý nét vẽ" onBack={props.onBack}
      footer={guideValid ? <>
        <ButtonRow>
          <SecondaryButton label="Bước trước" disabled={stageIndex === 0} onPress={() => { setPopupStage(null); setStageIndex((index) => Math.max(0, index - 1)); }} />
          {stageIndex < stageCount - 1
            ? <PrimaryButton label="Bước tiếp" onPress={() => {
              const nextStage = stageIndex + 1;
              setPopupStage(nextStage);
              setStageIndex(nextStage);
            }} />
            : <PrimaryButton label={isDraft && !draftAccepted ? 'Duyệt · cho trẻ xem' : 'Xong · chụp tranh'} onPress={() => {
              if (isDraft && !draftAccepted) setDraftAccepted(true);
              else props.onSkip();
            }} />}
        </ButtonRow>
        <TextButton label="Bỏ qua · chụp tranh" onPress={props.onSkip} />
      </> : <SecondaryButton label="Bỏ qua · chụp tranh" onPress={props.onSkip} />}
    >
      {props.error ? <Notice text={props.error} tone="error" /> : null}
      {items.length > 1 ? <Card>
        <Text style={{ color: palette.ink, fontSize: 15, fontWeight: '800', marginBottom: 10 }}>Chọn mẫu đã duyệt</Text>
        <View style={{ gap: 8 }}>
          {items.map((item) => {
            const active = item.catalog_entry_id === selected?.catalog_entry_id;
            return <SecondaryButton
              key={item.catalog_entry_id}
              label={`${active ? '✓ ' : ''}${item.title_vi}`}
              onPress={() => { setSelectedId(item.catalog_entry_id); setStageIndex(0); }}
            />;
          })}
        </View>
      </Card> : null}
      {guideValid && document && guide && stage ? <Card>
        {isDraft ? <View style={{ borderRadius: 12, backgroundColor: palette.warningSoft, padding: 12, gap: 4 }}>
          <Text style={{ color: palette.warning, fontSize: 13, lineHeight: 18, fontWeight: '800' }}>
            {draftAccepted
              ? 'Đã duyệt · trẻ có thể xem'
              : isRecipe
                ? 'Mẫu vẽ của Sketch2Life · người lớn xem trước'
                : props.draft?.contract === 'SvgTopicStrokeGuideConstructionDraftV1'
                ? 'AI dựng lại nét từ hình mẫu · người lớn xem trước'
                : props.draft?.contract === 'SvgTopicStrokeGuideSourceDraftV1'
                ? props.draft.generation_source === 'QWEN_SOURCE_PATH_DERIVATION'
                  ? 'AI sắp thứ tự nét từ SVG nguồn · người lớn xem trước'
                  : 'Bản nháp từ SVG nguồn · người lớn xem trước'
                : 'Bản nháp AI · người lớn xem trước'}
          </Text>
          {isRecipe ? null : <Text style={{ color: palette.warning, fontSize: 13, lineHeight: 18 }}>
            Chỉ dùng bản nháp sau khi người lớn kiểm tra hình và thứ tự nét.
          </Text>}
          {!isRecipe && props.draft?.reference_source ? <Text style={{ color: palette.warning, fontSize: 13, lineHeight: 18 }}>
            Tham chiếu: {props.draft.reference_source.dataset_name} · {props.draft.reference_source.license_id}
          </Text> : null}
        </View> : null}
        <Text style={{ color: palette.ink, fontSize: 18, fontWeight: '800', textAlign: 'center' }}>{title}</Text>
        {stageLabel ? <Text style={{ color: palette.violet, fontSize: 13, lineHeight: 18, fontWeight: '800', textAlign: 'center' }}>{stageLabel}</Text> : null}
        <Text style={{ color: palette.ink, fontSize: 15, lineHeight: 22, textAlign: 'center' }}>
          {`Bước ${stageIndex + 1} / ${stageCount} · ${stage.instruction_vi}`}
        </Text>
        {learning && learning.steps.slice(start, end).map((_, index) => (
          <GuideLearningCard
            key={index}
            learning={learning}
            openOnAdvance={popupStage === stageIndex && index === 0}
            stepIndex={start + index}
            stageIndex={stageIndex}
            stageCount={stageCount}
            audioSource={props.audioSource}
            photoSource={props.photoSource}
            videoSource={props.videoSource}
          />
        ))}
        <View>
          <ProgressiveSvgGuide
            document={document}
            referenceIllustration={referenceIllustration}
            showFinalReferenceAlongside={showFinalReferenceAlongside}
            sourceExactPathSequence={sourceExactPathSequence}
            guide={guide}
            stageIndex={stageIndex}
            onReplay={narration.replay}
            finalQuestion={pathGuide ? pathQuestion(props.packKey) : undefined}
          />
        </View>
        {pathGuide && !learning && narration.muted !== null ? <TextButton
          label={narration.muted ? 'Bật lời hướng dẫn' : 'Tắt lời hướng dẫn'}
          onPress={narration.toggle}
        /> : null}
        {showFinalReferenceAlongside && referenceSource ? <Text style={{
          color: palette.muted,
          fontSize: 13,
          lineHeight: 16,
          textAlign: 'center',
          marginTop: -2,
          marginBottom: 12,
        }}>
          Nét vẽ chuyển từ SVG <Text
            accessibilityRole="link"
            onPress={() => { if (referenceSource.dataset_uri) void Linking.openURL(referenceSource.dataset_uri); }}
            style={{ color: palette.violet, textDecorationLine: 'underline' }}
          >{referenceSource.dataset_name}</Text>
          {' · Màu gốc: '}
          <Text
            accessibilityRole="link"
            onPress={() => { if (referenceSource.dataset_uri) void Linking.openURL(referenceSource.dataset_uri); }}
            style={{ color: palette.violet, textDecorationLine: 'underline' }}
          >{referenceSource.dataset_name}</Text>
          {' · '}
          <Text
            accessibilityRole="link"
            onPress={() => { void Linking.openURL(referenceSource.license_uri); }}
            style={{ color: palette.violet, textDecorationLine: 'underline' }}
          >{referenceSource.license_id === 'CC-BY-SA-4.0' ? 'CC BY-SA 4.0' : referenceSource.license_id}</Text>
        </Text> : null}
      </Card> : <Card>
        <Text style={{ color: palette.ink, fontSize: 17, fontWeight: '800' }}>
          {props.busy
            ? 'Đang tìm hướng dẫn…'
            : props.catalogChecked
              ? props.error ? 'Chưa tải được mẫu đã duyệt' : 'Chưa có mẫu đã duyệt'
              : 'Tìm hướng dẫn có sẵn'}
        </Text>
        <Text style={{ color: palette.muted, lineHeight: 21, marginTop: 8 }}>
          {!props.catalogChecked
            ? 'Bạn vẫn có thể bỏ qua và chụp tranh.'
            : props.error
              ? 'Thư viện chưa phản hồi. Bạn có thể thử tạo gợi ý nét vẽ hoặc bỏ qua để chụp tranh.'
            : props.topic
              ? `Chưa có mẫu cho “${props.topic}”. Người lớn có thể tạo bản nháp gợi ý nét vẽ.`
              : 'Chọn chủ đề trước nếu muốn tạo gợi ý nét vẽ.'}
        </Text>
        {!props.catalogChecked
          ? <PrimaryButton label="Tìm mẫu đã duyệt" busy={props.busy} onPress={props.onFindCatalog} />
          : props.topic && !props.draft
            ? <PrimaryButton label="Tạo gợi ý nét vẽ" busy={props.busy} onPress={props.onGenerateDraft} />
            : null}
      </Card>}
    </ScreenFrame>
  );
}
