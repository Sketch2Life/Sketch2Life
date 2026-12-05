import type { ParentApiPort } from '../ports/ParentPorts';
import type { ContextEntryKind } from '../parentFamily';
import type { ShareField } from '../parentShares';

/** Groups, lesson feedback and the notes a parent keeps about a child. */
export class ParentFamilyUseCases {
  constructor(private readonly api: ParentApiPort) {}

  listGroups() { return this.api.listParentGroupMemberships(); }
  declineGroupInvitation(membershipId: string) { return this.api.declineParentGroupInvitation(membershipId); }
  acceptGroupInvitation(membershipId: string) { return this.api.acceptParentGroupInvitation(membershipId); }

  getLessonFeedback(lessonId: string) { return this.api.getLessonFeedbackState(lessonId); }
  sendLessonFeedback(lessonId: string, text: string) { return this.api.sendLessonFeedback(lessonId, text.trim()); }
  listLessonFeedbackReplies(lessonId: string) { return this.api.listLessonFeedbackReplies(lessonId); }

  listShareGrants(profileId: string, cursor?: string | null) { return this.api.listShareGrants(profileId, cursor); }
  createShareGrant(profileId: string, fields: ShareField[]) { return this.api.createShareGrant(profileId, fields); }
  revokeShareGrant(grantId: string, revision: number) { return this.api.revokeShareGrant(grantId, revision); }
  listShareDeliveries(grantId: string, cursor?: string | null) { return this.api.listShareDeliveries(grantId, cursor); }

  getSupportNeeds(profileId: string) { return this.api.getSupportNeeds(profileId); }
  saveSupportNeeds(profileId: string, expectedRevision: number, category: string, note: string) {
    return this.api.putSupportNeeds(profileId, {
      expectedRevision,
      category: category.trim() || null,
      note: note.trim() || null,
    });
  }
  listContextEntries(profileId: string) { return this.api.listContextEntries(profileId); }
  addContextEntry(profileId: string, kind: ContextEntryKind, text: string, approximateDate?: string | null) {
    return this.api.createContextEntry(profileId, { kind, text: text.trim(), approximateDate });
  }
}
