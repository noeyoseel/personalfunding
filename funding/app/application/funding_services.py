"""서비스 묶음: bootstrap이 만들어 presentation에 한 번에 넘기는 서비스 8개."""

from dataclasses import dataclass

from app.application.correction_service import CorrectionService
from app.application.funding_job_service import FundingJobService
from app.application.funding_query_service import FundingQueryService
from app.application.funding_retention_service import FundingRetentionService
from app.application.funding_service import FundingService
from app.application.invitation_service import InvitationService
from app.application.participation_service import ParticipationService
from app.application.receiver_service import ReceiverService


@dataclass(frozen=True)
class FundingServices:
    """presentation이 쓰는 서비스 묶음. 라우터는 이 값만 알면 됨."""

    funding: FundingService
    query: FundingQueryService
    invitation: InvitationService
    participation: ParticipationService
    correction: CorrectionService
    receiver: ReceiverService
    job: FundingJobService
    retention: FundingRetentionService
