import React from 'react';
import Constants from 'expo-constants';
import { ActivityIndicator, StatusBar, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import type { ParentApplicationModule } from '../application/ports/ParentApplicationModule';
import { rewritesLeft } from '../application/parentPhaseB';
import type { ParentMainTab } from './screens/ParentBottomBar';
import type { AppStep } from './navigation/workflowTypes';
import {
  canAnalyzeDrawing,
  canBeginContextStep,
  canConfirmDisplayedStory,
  lessonVersionPinFromDetail,
  selectProfileById,
} from './navigation/parentFlowV1';
import { useParentController } from './navigation/useParentController';
import { useParentPlatformController } from './navigation/useParentPlatformController';
import { AccountScreen } from './screens/AccountScreen';
import { ActivityScreen } from './screens/ActivityScreen';
import { AuthScreen } from './screens/AuthScreen';
import { CaptureScreen } from './screens/CaptureScreen';
import { ContextScreen } from './screens/ContextScreen';
import { DrawingSubjectScreen } from './screens/DrawingSubjectScreen';
import { HandoffScreen } from './screens/HandoffScreen';
import { HomeScreen } from './screens/HomeScreen';
import { IdeaScreen } from './screens/IdeaScreen';
import { SketchGuideScreen } from './screens/SketchGuideScreen';
import { TranscriptReviewScreen } from './screens/TranscriptReviewScreen';
import { VideoScreen } from './screens/VideoScreen';
import { VideoWatcher } from './components/VideoWatcher';
import { LessonGalleryScreen } from './screens/LessonGalleryScreen';
import { LessonSlidesScreen } from './screens/LessonSlidesScreen';
import { useLessonGuide, type LessonGuideState } from './navigation/useLessonGuide';
import { useLessonBlockSlides, type LessonBlockSlidesState } from './navigation/useLessonBlockSlides';
import { LessonPickerScreen } from './screens/LessonPickerScreen';
import { LearningPathScreen } from './screens/LearningPathScreen';
import { PreschoolPathScreen } from './screens/PreschoolPathScreen';
import { NotificationsScreen } from './screens/NotificationsScreen';
import { ParentBottomBar } from './screens/ParentBottomBar';
import { ParentVisualPreviewHarness } from './ParentVisualPreviewHarness';
import { ProfileFormScreen } from './screens/ProfileFormScreen';
import { ProfileScreen } from './screens/ProfileScreen';
import type { SceneStills } from '../domain/sceneStills';
import { StoryScreen } from './screens/StoryScreen';
import { StoryHistoryScreen } from './screens/StoryHistoryScreen';
import { QuotaScreen } from './screens/QuotaScreen';
import { ParentGroupsScreen } from './screens/ParentGroupsScreen';
import { ChildNotesScreen } from './screens/ChildNotesScreen';
import { ChildProfileScreen } from './screens/ChildProfileScreen';
import { useParentGroups } from './navigation/useParentGroups';
import { groupIsForChild } from '../application/parentFamily';
import { useChildNotes } from './navigation/useChildNotes';
import { useProfileShares, useShareDeliveries } from './navigation/useProfileShares';
import { TeacherScreen } from './screens/TeacherScreen';
import { useHomeLessons } from './navigation/useHomeLessons';
import { useLessonFeedback } from './navigation/useLessonFeedback';
import { TopicScreen } from './screens/TopicScreen';
import { UnderstandingScreen } from './screens/UnderstandingScreen';
import { LearningHomeNavigation, Notice, palette, ScreenFrame } from './components/ui';
import { useAppBack } from './components/useHardwareBack';
import { usePendingInvitations } from './navigation/usePendingInvitations';
import { useRunContents } from './navigation/useRunContents';
import { useRunCovers } from './navigation/useRunCovers';
import type { QuotaCardState } from '../application/parentQuotaCard';
import type { LessonDetail, ParentProfileViewV1, ParentVideoQuota } from '../domain/types';

type Props = { application: ParentApplicationModule };

export default function ParentExpoApp({ application }: Props): React.JSX.Element {
  const visualPreviewEnabled = __DEV__ && process.env.EXPO_PUBLIC_FEAT081_VISUAL_PREVIEW === 'true';

  return <>
    <StatusBar barStyle="dark-content" backgroundColor={palette.background} />
    {visualPreviewEnabled ? <ParentVisualPreviewHarness /> : <ParentExpoAppContent application={application} />}
  </>;
}

function ParentExpoAppContent({ application }: Props): React.JSX.Element {
  const parent = useParentController(application);
  const platform = useParentPlatformController(application);
  const selectedProfile = selectProfileById(parent.profiles, parent.selectedProfileId);
  // The inbox and the run list belong to one account: they are cleared on sign-out and on another sign-in.
  const accountSubject = parent.currentUser?.subject ?? null;
  React.useEffect(() => { platform.resetAccountData(); }, [accountSubject]);
  const runContents = useRunContents(application, platform.runs, parent.step === 'history' || parent.step === 'home', accountSubject);
  const runCovers = useRunCovers(application, platform.runs, runContents.contents, parent.step === 'home', accountSubject);
  const homeLessons = useHomeLessons(application, parent.step === 'home', accountSubject);
  // FEAT-109: groups, notes about a child and feedback on a lesson. Each reads only while its screen is open.
  const [familyScreen, setFamilyScreen] = React.useState<'groups' | 'notes' | 'child' | null>(null);
  // FEAT-115: the child whose own page is open; notes and the teacher screen follow that child.
  const [childPageId, setChildPageId] = React.useState<string | null>(null);
  const [notesFromChild, setNotesFromChild] = React.useState(false);
  // FEAT-117: the child whose groups are on screen, and whether the groups screen was opened from that child's page.
  const [groupsChildId, setGroupsChildId] = React.useState<string | null>(null);
  const [groupsFromChild, setGroupsFromChild] = React.useState(false);
  const childPageProfile = childPageId ? parent.profiles.find((item) => item.profile_id === childPageId) ?? null : null;
  const familyProfile = childPageProfile ?? parent.profile ?? selectedProfile;
  // FEAT-115: the settings list shows how many group invitations wait, so the groups are read there too.
  const groups = useParentGroups(application, parent.step === 'profile', accountSubject);
  const childNotes = useChildNotes(application, familyScreen === 'notes' ? familyProfile?.profile_id ?? null : null);
  // FEAT-110: sharing a child's profile with a teacher and the lessons the teacher taught.
  const shareProfileId = familyProfile?.profile_id ?? null;
  // FEAT-115: one teacher screen holds both, so both are read while either tab is open.
  const teacherOpen = parent.step === 'profile-sharing' || parent.step === 'lesson-history';
  const profileShares = useProfileShares(application, shareProfileId, teacherOpen);
  const shareDeliveries = useShareDeliveries(application, shareProfileId, teacherOpen);
  // FEAT-117: the lesson whose slides are open in the library, and the stroke guide for the slides on screen.
  const [slidesLesson, setSlidesLesson] = React.useState<LessonDetail | null>(null);
  React.useEffect(() => { if (parent.step !== 'lesson-library') setSlidesLesson(null); }, [parent.step]);
  const lessonGuide = useLessonGuide(
    application,
    parent.step === 'drawing-guide' ? parent.lesson : parent.step === 'lesson-library' ? slidesLesson : null,
  );
  const lessonBlocks = useLessonBlockSlides(
    application,
    parent.step === 'drawing-guide' ? parent.lesson : parent.step === 'lesson-library' ? slidesLesson : null,
  );
  const lessonFeedback = useLessonFeedback(application, parent.step === 'lesson-library' ? parent.galleryLesson?.lesson_id ?? null : null);
  React.useEffect(() => { setFamilyScreen(null); setSlidesLesson(null); setChildPageId(null); setGroupsChildId(null); setGroupsFromChild(false); }, [accountSubject]);
  React.useEffect(() => { if (parent.step !== 'profile') setFamilyScreen(null); }, [parent.step]);
  const [teacherReturnStep, setTeacherReturnStep] = React.useState<'home' | 'profile' | 'child'>('profile');
  const [pendingCaptureSource, setPendingCaptureSource] = React.useState<'camera' | 'gallery' | null>(null);
  // FEAT-104: where "Lượt tạo video" goes back to, and the balance shown when the video step runs out.
  const [quotaReturnStep, setQuotaReturnStep] = React.useState<'profile' | 'video'>('profile');
  const [videoQuotaSummaryLoaded, setVideoQuotaSummaryLoaded] = React.useState(false);
  const quotaExceededSummaryRequest = React.useRef(0);
  useAppBack(parent.step, () => parent.setStep('home'));
  const pending = usePendingInvitations(application, accountSubject, `${parent.step}:${parent.busy}:${parent.lessonLoadingId}`);

  // The history screen is reached from the tab bar, the profile, the story and the video screens: load it on arrival.
  // FEAT-115: the home screen shows the latest videos, so it reads the same list on arrival.
  React.useEffect(() => {
    if (parent.step !== 'history' && parent.step !== 'home') return;
    void platform.loadRuns(parent.profile?.profile_id);
  }, [parent.step, parent.profile?.profile_id, accountSubject]);

  React.useEffect(() => {
    const requestNumber = quotaExceededSummaryRequest.current + 1;
    quotaExceededSummaryRequest.current = requestNumber;
    setVideoQuotaSummaryLoaded(false);
    if (!parent.videoQuotaExceeded) return undefined;

    void platform.loadQuotaSummary().then((result) => {
      if (requestNumber === quotaExceededSummaryRequest.current) {
        setVideoQuotaSummaryLoaded(result.state === 'confirmed');
      }
    });
    return () => {
      if (requestNumber === quotaExceededSummaryRequest.current) quotaExceededSummaryRequest.current += 1;
    };
  }, [parent.videoQuotaExceeded]);

  // Invoices and payment links live only while the quota screen is open.
  React.useEffect(() => {
    if (parent.step !== 'quota') platform.clearQuotaScreenState();
  }, [parent.step]);

  // FEAT-105: the settings screen opens with the units left, so they are read on every arrival (FEAT-115: home too).
  const [settingsQuota, setSettingsQuota] = React.useState<QuotaCardState>('loading');
  const [settingsQuotaAttempt, setSettingsQuotaAttempt] = React.useState(0);
  React.useEffect(() => {
    if (parent.step !== 'profile' && parent.step !== 'home') return undefined;
    let current = true;
    setSettingsQuota('loading');
    void platform.loadQuotaSummary().then((result) => {
      if (!current) return;
      setSettingsQuota(result.state === 'confirmed' ? 'ready' : result.state === 'unavailable' ? 'unavailable' : 'failed');
    });
    return () => { current = false; };
  }, [parent.step, accountSubject, settingsQuotaAttempt]);

  /** FEAT-115 rev 3: the video list is a tab root; the phone's back button returns to the home screen. */
  function openHistory(): void {
    parent.setStep('history');
  }

  function openSharing(): void {
    setTeacherReturnStep(parent.step === 'home' ? 'home' : familyScreen === 'child' ? 'child' : 'profile');
    const fromHome = parent.step === 'home';
    if (fromHome) setChildPageId(null);
    const selected = fromHome ? parent.profile ?? selectedProfile : familyProfile;
    if (!selected) {
      parent.setStep('profile');
      return;
    }
    parent.selectProfile(selected);
    parent.setStep('profile-sharing');
  }

  function openChildPage(profile: ParentProfileViewV1): void {
    parent.clearError();
    parent.selectProfile(profile);
    setChildPageId(profile.profile_id);
    setFamilyScreen('child');
  }

  function openNotifications(): void {
    parent.setStep('notifications');
    void platform.loadNotifications();
  }

  function openQuota(): void {
    setQuotaReturnStep(parent.step === 'video' ? 'video' : 'profile');
    parent.setStep('quota');
    void platform.loadQuota();
  }

  function navigateMainTab(tab: ParentMainTab): void {
    parent.clearError();
    if (tab === 'home') return parent.setStep('home');
    if (tab === 'profiles') return parent.setStep('profile');
    if (tab === 'lessons') return void parent.openLessons('gallery');
    if (tab === 'activity') return openHistory();
  }

  function startCaptureFlow(source: 'camera' | 'gallery' | null, targetProfile: typeof selectedProfile = selectedProfile): void {
    parent.clearError();
    if (parent.activeRun) {
      setPendingCaptureSource(null);
      void parent.resumeActiveRun();
      return;
    }

    setPendingCaptureSource(source);
    if (targetProfile) void parent.continueWithProfile(targetProfile);
    else if (!parent.profiles.length) parent.setStep('profile-create');
    else parent.setStep('profile');
  }

  function startOrResume(): void {
    startCaptureFlow(null);
  }

  function mainSection(activeTab: ParentMainTab, content: React.ReactNode): React.JSX.Element {
    return <View style={{ flex: 1 }}>{content}<ParentBottomBar
      activeTab={activeTab}
      onNavigate={navigateMainTab}
      onStart={startOrResume}
      startLabel={parent.activeRun ? 'Tiếp tục' : 'Bắt đầu'}
      badges={{ lessons: pending.lessons > 0, profiles: pending.groups > 0 || Boolean(platform.notificationsUnreadCount) }}
    /></View>;
  }

  if (parent.step === 'auth') {
    return <AuthScreen
      busy={parent.busy === 'auth' || parent.bootstrapBusy}
      error={parent.authError || (parent.bootstrapBusy ? 'Đang xác thực tài khoản và tải hồ sơ…' : '')}
      googleAndroidClientId={parent.publicSettings.googleAndroidClientId}
      googleWebClientId={parent.publicSettings.googleWebClientId}
      onSignIn={(email, password) => parent.authenticate('signin', email, password)}
      onSignUp={(email, password) => parent.authenticate('signup', email, password)}
      onReset={parent.resetPassword}
      onGoogleSignIn={parent.signInWithGoogle}
      onClearAuthError={parent.clearAuthError}
    />;
  }

  if (parent.bootstrapBusy) {
    return <SafeAreaView edges={['top', 'right', 'bottom', 'left']} style={{ flex: 1, backgroundColor: palette.background, alignItems: 'center', justifyContent: 'center', gap: 12 }}>
      <ActivityIndicator color={palette.violet} />
      <Text style={{ color: palette.muted }}>Đang tải hồ sơ và quyền xử lý…</Text>
    </SafeAreaView>;
  }

  if (parent.step === 'profile' && familyScreen === 'groups') {
    const shownChildId = groupsChildId && parent.profiles.some((item) => item.profile_id === groupsChildId)
      ? groupsChildId
      : familyProfile?.profile_id ?? parent.profiles[0]?.profile_id ?? null;
    return mainSection('profiles', <ParentGroupsScreen
      groups={groups}
      childProfiles={parent.profiles.map((item) => ({ profile_id: item.profile_id, display_name: item.display_name }))}
      childId={shownChildId}
      onChildChange={setGroupsChildId}
      onBack={() => setFamilyScreen(groupsFromChild && childPageProfile ? 'child' : null)}
      loadLessons={async (groupId) => (await application.family.listGroupLessons(groupId)).items}
      onOpenLesson={(lessonId) => { setFamilyScreen(null); void parent.openLessonInLibrary(lessonId); }}
      onOpenLibrary={() => { setFamilyScreen(null); void parent.openLessons('gallery'); }}
    />);
  }

  if (parent.step === 'profile' && familyScreen === 'notes' && familyProfile) {
    return mainSection('profiles', <ChildNotesScreen childName={familyProfile.display_name} notes={childNotes} onBack={() => setFamilyScreen(notesFromChild ? 'child' : null)} />);
  }

  if (parent.step === 'profile' && familyScreen === 'child' && childPageProfile) {
    return mainSection('profiles', <ChildProfileScreen
      profile={childPageProfile}
      pendingDeletions={parent.pendingDeletions}
      consentState={parent.consentState}
      busy={parent.busy}
      pendingDeletionLoadingId={parent.pendingDeletionLoadingId}
      error={parent.error}
      onEdit={(profile) => { parent.clearProfileFormErrors(); parent.setProfileBeingEdited(profile); parent.setStep('profile-edit'); }}
      onRequestDeletion={(profile) => void parent.requestProfileDeletion(profile)}
      onRefreshPendingDeletion={(profileId) => void parent.refreshPendingDeletion(profileId)}
      onOpenNotes={() => { setNotesFromChild(true); setFamilyScreen('notes'); }}
      onOpenTeacher={openSharing}
      onOpenGroups={() => { setGroupsChildId(childPageProfile.profile_id); setGroupsFromChild(true); setFamilyScreen('groups'); }}
      groupCount={groups.loaded
        ? groups.items.filter((item) => item.state === 'ACTIVE' && groupIsForChild(item, childPageProfile.profile_id)).length
        : null}
      onBack={() => { setChildPageId(null); setFamilyScreen(null); }}
    />);
  }

  if (parent.step === 'profile') {
    return mainSection('profiles', <ProfileScreen
      profiles={parent.profiles}
      pendingDeletions={parent.pendingDeletions}
      selectedProfileId={parent.selectedProfileId}
      activeRun={parent.activeRun}
      busy={parent.busy}
      pendingDeletionLoadingId={parent.pendingDeletionLoadingId}
      consentState={parent.consentState}
      error={parent.error}
      user={parent.currentUser}
      onOpenChild={openChildPage}
      onCreate={() => {
        parent.clearProfileFormErrors();
        parent.clearError();
        parent.setProfileBeingEdited(null);
        parent.setStep('profile-create');
      }}
      onOpenAccount={() => parent.setStep('account')}
      sketchGuideEnabled={parent.guideEnabled}
      onSketchGuideEnabled={parent.setGuideEnabled}
      onOpenNotifications={openNotifications}
      notificationsUnread={platform.notificationsUnreadCount}
      onOpenQuota={openQuota}
      quota={platform.quota}
      quotaState={settingsQuota}
      onOpenGroups={() => { setGroupsChildId(selectedProfile?.profile_id ?? null); setGroupsFromChild(false); setFamilyScreen('groups'); }}
      groupInvitations={groups.items.filter((item) => item.state === 'INVITED').length}
      appVersion={Constants.expoConfig?.version ?? null}
      onSignOut={() => void parent.signOut()}
    />);
  }

  if (parent.step === 'home') {
    return mainSection('home', <HomeScreen
      profiles={parent.profiles}
      selectedProfile={selectedProfile}
      activeRun={parent.activeRun}
      error={parent.error}
      onManageProfiles={() => { parent.clearError(); parent.setStep('profile'); }}
      onCreateProfile={() => {
        parent.clearProfileFormErrors();
        parent.clearError();
        parent.setProfileBeingEdited(null);
        parent.setStep('profile-create');
      }}
      onSelectProfile={parent.selectProfile}
      onOpenNotifications={openNotifications}
      onOpenLessons={() => void parent.openLessons('gallery')}
      onResumeRun={parent.resumeActiveRun}
      onStart={startOrResume}
      unreadCount={platform.notificationsUnreadCount}
      quota={platform.quota}
      quotaState={settingsQuota}
      onOpenQuota={openQuota}
      runs={platform.runs}
      runContents={runContents.contents}
      runCovers={runCovers}
      onWatchRun={(runId) => void parent.watchHistoryRun(runId)}
      onOpenHistory={openHistory}
      lessons={homeLessons.items}
      lessonStatus={homeLessons.status}
      onRetryLessons={homeLessons.retry}
      onOpenLesson={(lessonId) => void parent.openLessonInLibrary(lessonId)}
    />);
  }

  if (parent.step === 'profile-create' || parent.step === 'profile-edit') {
    const isEditing = parent.step === 'profile-edit';
    return <ProfileFormScreen
      key={isEditing ? parent.profileBeingEdited?.revision_no : 'create'}
      mode={isEditing ? 'edit' : 'create'}
      profile={parent.profileBeingEdited}
      busy={parent.busy === 'profile' || parent.busy === 'profile-update'}
      error={parent.error}
      fieldErrors={parent.profileFieldErrors}
      onCreate={parent.createProfileAndReturn}
      onUpdate={parent.updateProfile}
      onBack={() => { parent.clearError(); parent.setStep('profile'); }}
    />;
  }

  if (parent.step === 'lesson-library' && slidesLesson) {
    return mainSection('lessons', <LessonSlidesScreen
      lesson={slidesLesson}
      guide={lessonGuide}
      blocks={lessonBlocks}
      photoSource={(photoId) => application.learning.guidePhotoSource(photoId)}
      videoSource={(videoId) => application.learning.guideVideoSource(videoId)}
      finishLabel="Xong"
      onFinish={() => setSlidesLesson(null)}
      onBack={() => setSlidesLesson(null)}
    />);
  }

  if (parent.step === 'lesson-library') {
    return mainSection('lessons', <LessonGalleryScreen
      onOpenSlides={setSlidesLesson}
      onRetry={() => navigateMainTab('lessons')}
      mode="gallery"
      lessons={parent.lessons}
      selectedLesson={parent.galleryLesson}
      onClearError={parent.clearLessonError}
      selectedPresetVersionId={parent.lesson?.version_id ?? null}
      lessonInvitations={parent.lessonInvitations}
      groupInvitations={parent.groupInvitations}
      loading={parent.lessonLoading}
      loadingId={parent.lessonLoadingId}
      error={parent.lessonError}
      onOpenLesson={(lessonId) => void parent.chooseLesson(lessonId)}
      onUseLesson={(detail) => void parent.startSessionWithLesson(detail, selectedProfile ?? null)}
      onAcceptLessonInvitation={(id) => void parent.acceptLessonInvitation(id)}
      onDeclineLessonInvitation={(id) => void parent.declineLessonInvitation(id)}
      onAcceptGroupInvitation={(id) => void parent.acceptGroupInvitation(id)}
      feedback={lessonFeedback}
      onOpenGroups={() => { setGroupsChildId(selectedProfile?.profile_id ?? null); setGroupsFromChild(false); setFamilyScreen('groups'); parent.setStep('profile'); }}
      onBack={() => parent.setStep('home')}
    />);
  }

  if (parent.step === 'account') {
    return mainSection('profiles', <AccountScreen
      user={parent.currentUser}
      busy={parent.busy === 'password'}
      error={parent.accountError}
      onChangePassword={parent.changePassword}
      onResetPassword={parent.resetCurrentPassword}
      onBack={() => parent.setStep('profile')}
    />);
  }

  if (parent.step === 'notifications') return mainSection('profiles', <NotificationsScreen
    capability={platform.capabilities.notifications}
    items={platform.notifications}
    unreadCount={platform.notificationsUnreadCount}
    loading={platform.notificationsBusy}
    error={platform.notificationsError}
    hasMore={Boolean(platform.notificationsCursor)}
    onLoad={() => void platform.loadNotifications()}
    onLoadMore={() => void platform.loadNotifications(platform.notificationsCursor)}
    onMarkRead={(id) => void platform.markNotificationRead(id)}
    onMarkAllRead={() => void platform.markAllNotificationsRead()}
    onBack={() => parent.setStep('profile')}
  />);
  if (parent.step === 'quota') return mainSection('profiles', <QuotaScreen
    capability={platform.capabilities.quota}
    quota={platform.quota}
    products={platform.quotaProducts}
    invoices={platform.quotaInvoices}
    paymentSettings={platform.quotaPaymentSettings}
    loading={platform.quotaBusy}
    checkoutBusy={platform.quotaCheckoutBusy}
    actionInvoiceId={platform.quotaActionInvoiceId}
    error={platform.quotaError}
    paymentStatus={platform.quotaPaymentStatus}
    now={platform.quotaClock}
    reconcileSecondsRemaining={platform.quotaReconcileSecondsRemaining}
    onLoad={() => void platform.loadQuota()}
    onCheckout={(productId, provider) => void platform.checkoutQuotaProduct(productId, provider)}
    onResumePayment={(invoiceId, url) => void platform.resumeQuotaPayment(invoiceId, url)}
    onReconcile={(invoiceId) => void platform.reconcileQuotaInvoice(invoiceId)}
    onCancel={(invoiceId) => void platform.cancelExpiredQuotaInvoice(invoiceId)}
    onBack={() => parent.setStep(quotaReturnStep)}
  />);
  if (parent.step === 'history') return mainSection('activity', <StoryHistoryScreen
    capability={platform.capabilities.runs}
    runs={platform.runs}
    loading={platform.runsBusy}
    error={platform.runsError}
    hasMore={Boolean(platform.runsCursor)}
    contents={runContents.contents}
    onRetryContents={runContents.retry}
    onLoad={() => void platform.loadRuns(parent.profile?.profile_id)}
    onLoadMore={() => void platform.loadRuns(parent.profile?.profile_id, platform.runsCursor)}
    onCancel={(id) => void platform.cancelRun(id)}
    onDelete={(id) => void platform.deleteRun(id)}
    onWatch={(id) => void parent.watchHistoryRun(id)}
    onCapture={() => parent.setStep('home')}
  />);
  if (teacherOpen) return mainSection('profiles', <TeacherScreen
    childName={familyProfile?.display_name ?? 'bé'}
    tab={parent.step === 'lesson-history' ? 'lessons' : 'share'}
    onTab={(tab) => parent.setStep(tab === 'lessons' ? 'lesson-history' : 'profile-sharing')}
    shares={profileShares}
    deliveries={shareDeliveries}
    onBack={() => {
      if (teacherReturnStep !== 'child') return parent.setStep(teacherReturnStep);
      parent.setStep('profile');
      setFamilyScreen('child');
    }}
  />);

  return <View style={{ flex: 1 }}>
    <LearningHomeNavigation onHome={parent.step === 'entry' ? null : () => {
      setPendingCaptureSource(null);
      parent.leaveWait('home');
    }}>
      {renderLearningStep(parent, platform, pendingCaptureSource, () => setPendingCaptureSource(null),
        (revisionId) => application.learning.getSceneStillsV1(parent.contextRun?.run_id ?? '', revisionId, true),
        videoQuotaSummaryLoaded ? platform.quota : null, openQuota, lessonGuide, lessonBlocks,
        (photoId) => application.learning.guidePhotoSource(photoId),
        (videoId) => application.learning.guideVideoSource(videoId))}
    </LearningHomeNavigation>
    <VideoWatcher connectionNotice={parent.videoConnectionNotice} run={parent.contextRun} onVideoStep={parent.step === 'video'} onOpenVideo={() => parent.setStep('video')} onPoll={() => void parent.pollVideoQuietly()} />
  </View>;
}

function renderLearningStep(
  parent: ReturnType<typeof useParentController>,
  platform: ReturnType<typeof useParentPlatformController>,
  pendingCaptureSource: 'camera' | 'gallery' | null,
  clearPendingCaptureIntent: () => void,
  loadStills: (revisionId: string) => Promise<SceneStills>,
  quotaSummary: ParentVideoQuota | null,
  onOpenQuota: () => void,
  lessonGuide: LessonGuideState,
  lessonBlocks: LessonBlockSlidesState,
  guidePhotoSource: (photoId: string) => Promise<{ uri: string; headers: Record<string, string> }>,
  guideVideoSource: (videoId: string) => Promise<{ uri: string; headers: Record<string, string> }>,
): React.JSX.Element {
  const step: AppStep = parent.step;
  const lessonPin = lessonVersionPinFromDetail(parent.lesson);
  const canOpenGuide = canBeginContextStep({
    profileId: parent.profile?.profile_id ?? '', topic: parent.topic, adultIdea: parent.idea, lessonPin,
  });
  const canAnalyze = canAnalyzeDrawing({
    runId: parent.contextRun?.run_id,
    contextConfirmed: parent.contextConfirmed,
    photoSelected: Boolean(parent.photo),
  });
  // A story the server already holds (resume, rewrite, video) needs no activity selection again.
  const storyReady = Boolean(
    parent.contextRun?.run_id
    && parent.contextConfirmed
    && parent.subjectConfirmed
    && (parent.contextRun.main_activity?.state === 'SELECTED' || parent.story),
  );
  const storyBlockedReason = 'Hãy hoàn tất lựa chọn hoạt động và xác nhận ngữ cảnh trước khi xem câu chuyện.';
  const canConfirmStory = canConfirmDisplayedStory({
    runId: parent.contextRun?.run_id,
    displayedRunId: parent.storyDisplayedRunId,
    storyPresent: Boolean(parent.story),
    subjectConfirmed: parent.subjectConfirmed,
    storyConfirmed: parent.storyConfirmed && !parent.storyConfirmationRequired,
    storyRevisionNo: parent.storyRevisionNo,
    storySha256: parent.storySha256,
  });
  if (step === 'entry') return <LearningPathScreen
    error={parent.error}
    onTopic={() => { clearPendingCaptureIntent(); void parent.beginTopicPath(); }}
    onLesson={() => { clearPendingCaptureIntent(); parent.beginLessonPath(); }}
    onPreschool={() => { clearPendingCaptureIntent(); void parent.openPreschoolPath(); }}
    onBack={() => parent.setStep('home')}
  />;
  if (step === 'preschool-path') return <PreschoolPathScreen path={parent.preschoolPath} loading={parent.pathLoading}
    error={parent.pathError} onRetry={() => void parent.openPreschoolPath()}
    onSelect={(item) => void parent.choosePathLesson(item)} onBack={() => parent.setStep('entry')} />;
  if (step === 'topic') return <TopicScreen
    topic={parent.topic}
    selectedTopicId={parent.selectedTopicId}
    cards={parent.topicSuggestions}
    loading={parent.topicSuggestionBusy}
    error={parent.topicSuggestionError}
    canContinue={parent.topic.trim().length >= 2 && !parent.topicSuggestionBusy && !parent.subjectSuggestionBusy}
    onSelect={parent.selectTopicCard}
    onTopic={parent.setCustomTopic}
    onRefresh={() => void parent.refreshTopicSuggestions()}
    onContinue={() => void parent.continueTopicSelection()}
    onSkip={parent.skipTopicSelection}
    onBack={() => parent.setStep('entry')}
  />;
  if (step === 'subject') return <DrawingSubjectScreen
    topic={parent.topic}
    topicId={parent.selectedTopicId}
    cards={parent.subjectSuggestions}
    generationSource={parent.subjectSuggestionSets.at(-1)?.generation_source ?? null}
    selectedSubject={parent.intendedDrawingSubject}
    customSubject={parent.customDrawingSubject}
    loading={parent.subjectSuggestionBusy}
    validating={parent.subjectSuggestionBusy}
    error={parent.subjectSuggestionError}
    validationMessage={parent.subjectValidationMessage}
    canContinue={Boolean(parent.intendedDrawingSubject.trim())
      && (!parent.customDrawingSubject.trim() || parent.subjectValidationMessage.length > 0)
      && !parent.subjectSuggestionBusy}
    onSelect={parent.selectDrawingSubject}
    onCustomSubject={parent.setCustomSubject}
    onValidate={() => void parent.validateCustomDrawingSubject()}
    onRefresh={() => void parent.refreshSubjectSuggestions()}
    onContinue={parent.continueFromSubjectSelection}
    onBack={() => parent.setStep('topic')}
  />;
  if (step === 'idea') return <IdeaScreen
    pathLesson={Boolean(parent.pathLesson)}
    topic={parent.topic}
    idea={parent.idea}
    audio={parent.audio}
    guideEnabled={parent.guideEnabled}
    guideBase64={parent.guideBase64}
    guideBusy={parent.guideBusy}
    guideError={parent.guideError}
    lesson={parent.lesson}
    canContinue={canOpenGuide}
    error={parent.error}
    onIdea={parent.setIdea}
    onAudio={parent.setAudio}
    onGuideToggle={parent.setGuideEnabled}
    onGenerateGuide={() => void parent.createGuide()}
    sharedGuides={parent.sharedGuides}
    onOpenSharedGuide={(item) => void parent.openSharedGuide(item)}
    onOpenLessons={() => void parent.openLessons('picker')}
    onContinue={parent.openDrawingGuide}
    onBack={() => parent.setStep(parent.pathLesson ? 'preschool-path' : parent.lesson ? 'lessons' : parent.selectedTopicId ? 'subject' : 'topic')}
  />;
  if (step === 'sketch-guide') return <SketchGuideScreen
    subjectId={parent.pathLesson?.subject_id}
    packKey={parent.pathLesson?.pack_key}
    topic={parent.topic}
    layout={null}
    draft={parent.guideDraft}
    audioSource={parent.guideAudioSource}
    photoSource={parent.guidePhotoSource}
    videoSource={parent.guideVideoSource}
    catalogChecked
    busy={parent.guideBusy}
    error={parent.guideError}
    onFindCatalog={() => undefined}
    onGenerateDraft={() => void parent.createGuide()}
    onSkip={parent.openDrawingGuide}
    onBack={() => parent.setStep('idea')}
  />;
  // FEAT-117: the lesson path shows the lesson as slides, with the strokes of each drawing step, before the photo.
  if (step === 'drawing-guide' && parent.lesson) return <LessonSlidesScreen
    lesson={parent.lesson}
    guide={lessonGuide}
    blocks={lessonBlocks}
    photoSource={guidePhotoSource}
    videoSource={guideVideoSource}
    finishLabel="Xong · chụp tranh"
    onFinish={() => void parent.openContextReview()}
    skipLabel="Bỏ qua · chụp tranh"
    onSkip={() => void parent.openContextReview()}
    onBack={() => parent.setStep('idea')}
  />;
  if (step === 'lessons') return <LessonPickerScreen
    lessons={parent.lessons}
    selectedId={parent.lesson?.lesson_id ?? ''}
    loading={parent.lessonLoading}
    loadingId={parent.lessonLoadingId}
    error={parent.lessonError}
    onSelect={(id) => void parent.chooseLesson(id)}
    onClear={() => { parent.setLesson(null); parent.setStep('idea'); }}
    onBack={() => parent.setStep(parent.lesson || parent.topic.trim() ? 'idea' : 'entry')}
  />;
  if (step === 'context') return <ContextScreen
    profile={parent.profile}
    contextRun={parent.contextRun}
    busy={parent.busy === 'context-create' || parent.busy === 'context-confirmation'}
    confirmed={parent.contextConfirmed}
    error={parent.error}
    onRetryCreate={() => void parent.retryContextCreation()}
    onConfirm={() => void parent.confirmContext()}
    onContinue={parent.continueToCapture}
    onBack={parent.contextRun?.context_confirmed ? undefined : parent.contextRun ? () => parent.setStep('activity') : () => parent.setStep(parent.hasDrawingGuide ? 'drawing-guide' : 'idea')}
  />;
  if (step === 'capture') return <CaptureScreen
    photo={parent.photo}
    canAnalyze={canAnalyze}
    analysisBusy={parent.busy === 'context-create' || parent.busy === 'understanding'}
    closingRun={parent.busy === 'close-unresolved-run'}
    flowError={parent.error}
    runExists={Boolean(parent.contextRun?.run_id)}
    analysisFailed={parent.contextRun?.run_state === 'INPUT_REVIEW' && parent.contextRun.job_state === 'FAILED'}
    retakeAvailable={parent.retakeAvailable}
    initialCaptureSource={pendingCaptureSource}
  onCaptureIntentHandled={clearPendingCaptureIntent}
    onPhoto={parent.setPhoto}
    onContinue={() => void parent.analyzeDrawingForCurrentRun()}
    onCheckStatus={() => void parent.resumeActiveRun()}
    onCloseUnresolvedRun={() => void parent.closeUnresolvedDrawingRun()}
    onBack={() => parent.leaveWait(parent.contextRun ? 'context' : 'idea')}
  />;
  if (step === 'understanding' && parent.candidate) return <UnderstandingScreen
    candidate={parent.candidate}
    subject={parent.subject}
    busy={parent.busy === 'subject'}
    error={parent.error}
    onSubject={parent.setSubject}
    subjectRoles={parent.subjectRoles}
    onRenameSecondary={parent.renameSecondarySubject}
    onToggleSecondary={parent.toggleSecondarySubject}
    onMakeMain={parent.makeMainSubject}
    needsChoice={parent.mainChoiceNeeded}
    onKeepMain={parent.keepMainSubject}
    onConfirm={() => void parent.confirmSubject()}
    onBack={() => parent.leaveWait('capture')}
  />;
  if (step === 'activity') return <ActivityScreen
    topic={parent.topic}
    subject={parent.subject}
    activities={parent.activitySuggestions}
    selectedIndex={parent.selectedActivityIndex}
    loading={parent.activityBusy}
    saving={parent.busy === 'activity-selection'}
    attempted={parent.activityAttempted}
    error={parent.activityError || parent.error}
    onRetry={parent.activityCanRetry ? () => void parent.requestActivityList(true) : undefined}
    onSelect={parent.chooseActivity}
    onContinue={() => void parent.selectActivity()}
    onCancel={() => void parent.cancelEmptyActivityRun()}
    onBack={() => parent.setStep(parent.contextRun?.context_confirmed ? 'context' : 'understanding')}
  />;
  if (step === 'transcript') return <TranscriptReviewScreen
    transcript={parent.transcript}
    waiting={parent.transcriptWaiting}
    text={parent.transcriptText}
    edited={parent.transcriptEdited}
    busy={parent.busy === 'transcript-confirm'}
    error={parent.error}
    onText={parent.setTranscriptText}
    onConfirm={() => void parent.confirmTranscriptReview()}
    onRefresh={() => void parent.refreshTranscript()}
    onBack={() => parent.leaveWait('capture')}
  />;
  if (step === 'video') return <VideoScreen
    panel={parent.videoPanel}
    quotaExceeded={parent.videoQuotaExceeded}
    quotaSummary={quotaSummary}
    onOpenQuota={onOpenQuota}
    runId={parent.contextRun?.run_id ?? null}
    activity={parent.contextRun?.main_activity?.selected ?? null}
    busy={['video-request', 'video-playback', 'video-unsuitable', 'video-complete', 'video-refresh'].includes(parent.busy) ? parent.busy : ''}
    error={parent.error || parent.videoConnectionNotice}
    playback={parent.playback}
    reason={parent.videoReason}
    markingUnsuitable={parent.markingUnsuitable}
    onReason={parent.setVideoReason}
    onRequest={() => void parent.requestVideo()}
    onPlay={() => void parent.playVideo()}
    onPlaybackError={parent.onPlaybackError}
    onStartUnsuitable={parent.startUnsuitable}
    onCancelUnsuitable={parent.cancelUnsuitable}
    onConfirmUnsuitable={() => void parent.markVideoUnsuitable()}
    onComplete={() => void parent.completeRun()}
    onBackToStory={() => parent.leaveWait('story')}
    onOpenHistory={() => parent.leaveWait('history')}
    onRefresh={() => void parent.refreshVideo()}
    onBack={() => parent.leaveWait(parent.videoBackStep)}
  />;
  if (step === 'story') return <StoryScreen
    loadStills={loadStills}
    story={parent.story}
    storyReady={storyReady}
    blockedReason={storyBlockedReason}
    rewriteCount={parent.rewriteCount}
    rewriteInstruction={parent.rewriteInstruction}
    busy={parent.busy === 'story' || parent.busy === 'rewrite' || parent.busy === 'confirm-story'}
    attempted={parent.storyAttempted}
    generating={parent.busy === 'story'}
    canConfirm={canConfirmStory}
    error={parent.error}
    confirmed={parent.storyConfirmed}
    rewriting={parent.busy === 'rewrite'}
    rewriteNotice={parent.rewriteNotice}
    rewriteAfterVideo={parent.rewriteAfterVideo}
    confirmationRequired={parent.storyConfirmationRequired}
    onlyCancel={parent.storyOnlyCancel}
    rewritesLeft={rewritesLeft(parent.storyRevisionNo)}
    onOpenVideo={() => void parent.openVideoStep()}
    onRewriteInstruction={parent.setRewriteInstruction}
    onRewrite={() => void parent.rewriteStory(parent.rewriteInstruction)}
    onConfirm={() => void parent.confirmStory()}
    onRefresh={() => void parent.refreshStory()}
    onOpenHistory={() => parent.leaveWait('history')}
    onBack={() => parent.leaveWait(parent.story ? 'home' : 'activity')}
  />;
  if (step === 'handoff') return <HandoffScreen
    storyTitle={parent.story?.title ?? ''}
    events={parent.events}
    videoCapability={platform.capabilities.video}
    jobStage={{ state: 'idle', stage: 'idle' }}
    onResumeActiveRun={parent.resumeActiveRun}
  />;

  return <ScreenFrame title="Không thể mở bước này" onBack={parent.backToProfile}>
    <Notice text={parent.error || 'Dữ liệu buổi học chưa đủ. Tải lại hồ sơ rồi thử lại.'} tone="error" />
  </ScreenFrame>;
}
