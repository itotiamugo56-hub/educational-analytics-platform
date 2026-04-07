"""HTTP client for Person C's analytics service."""

import httpx
from typing import Optional

from ..core.exceptions.api_exceptions import DownstreamServiceError
from ..schemas.response.student import StudentAnalyticsResponse


class AnalyticsClient:
    """Client for analytics service (Person C)."""
    
    def __init__(self, base_url: str, timeout: int = 30):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
    
    async def get_student_analytics(
        self,
        student_id: str,
        tenant_id: str,
        min_score: Optional[float] = None,
        max_score: Optional[float] = None,
        limit: int = 50,
    ) -> StudentAnalyticsResponse:
        """Fetch student analytics from downstream service."""
        params = {
            "tenant_id": tenant_id,
            "min_score": min_score,
            "max_score": max_score,
            "limit": limit,
        }
        # Remove None values
        params = {k: v for k, v in params.items() if v is not None}
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/v1/analytics/student/{student_id}",
                    params=params,
                )
                response.raise_for_status()
                data = response.json()
                
                # Transform to our schema
                return StudentAnalyticsResponse(
                    student_id=student_id,
                    subjects=[
                        {
                            "subject_id": subj.get("subject_id", "overall"),
                            "metrics": {
                                "mean": subj.get("descriptive", {}).get("mean"),
                                "z_score": subj.get("comparative", {}).get("z_score"),
                                "percentile": subj.get("comparative", {}).get("percentile"),
                                "risk_probability": subj.get("predictive", {}).get("risk_probability"),
                            }
                        }
                        for subj in data.get("analytics", [])
                        if self._filter_subject(subj, min_score, max_score)
                    ][:limit],
                )
        except httpx.HTTPError as e:
            raise DownstreamServiceError("analytics", str(e))
        except Exception as e:
            raise DownstreamServiceError("analytics", f"Unexpected error: {str(e)}")
    
    async def get_class_analytics(
        self,
        class_id: str,
        tenant_id: str,
    ) -> dict:
        """Fetch basic class analytics from downstream service."""
        params = {"tenant_id": tenant_id}
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/v1/analytics/class/{class_id}",
                    params=params,
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            raise DownstreamServiceError("analytics", str(e))
    
    async def get_class_analytics_advanced(
        self,
        class_id: str,
        tenant_id: str,
    ) -> dict:
        """Fetch advanced class analytics with clustering and anomalies."""
        params = {"tenant_id": tenant_id}
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/v1/analytics/class/{class_id}/advanced",
                    params=params,
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            raise DownstreamServiceError("analytics", str(e))
    
    async def get_class_risk_profile(
        self,
        class_id: str,
        tenant_id: str,
        risk_threshold: float,
    ) -> dict:
        """Fetch class risk distribution."""
        params = {
            "tenant_id": tenant_id,
            "risk_threshold": risk_threshold,
        }
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/v1/analytics/class/{class_id}/risk-profile",
                    params=params,
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            raise DownstreamServiceError("analytics", str(e))
    
    async def get_student_trajectory(
        self,
        student_id: str,
        tenant_id: str,
        subject_id: Optional[str] = None,
    ) -> dict:
        """Fetch student trajectory."""
        params = {"tenant_id": tenant_id}
        if subject_id:
            params["subject_id"] = subject_id
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/v1/analytics/student/{student_id}/trajectory",
                    params=params,
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            raise DownstreamServiceError("analytics", str(e))
    
    async def get_class_trajectory(
        self,
        class_id: str,
        tenant_id: str,
    ) -> dict:
        """Fetch class trajectory."""
        params = {"tenant_id": tenant_id}
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/v1/analytics/class/{class_id}/trajectory",
                    params=params,
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            raise DownstreamServiceError("analytics", str(e))
    
    async def get_student_correlations(
        self,
        student_id: str,
        tenant_id: str,
    ) -> dict:
        """Fetch student subject correlations."""
        params = {"tenant_id": tenant_id}
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/v1/analytics/student/{student_id}/correlations",
                    params=params,
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            raise DownstreamServiceError("analytics", str(e))
    
    async def get_class_correlations(
        self,
        class_id: str,
        tenant_id: str,
    ) -> dict:
        """Fetch class correlation matrix."""
        params = {"tenant_id": tenant_id}
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/v1/analytics/class/{class_id}/correlations",
                    params=params,
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            raise DownstreamServiceError("analytics", str(e))
    
    async def get_class_early_warning(
        self,
        class_id: str,
        tenant_id: str,
        risk_threshold: float = 0.5,
    ) -> dict:
        """Fetch early warning alerts for class."""
        params = {"tenant_id": tenant_id, "risk_threshold": risk_threshold}
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/v1/analytics/class/{class_id}/early-warning",
                    params=params,
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            raise DownstreamServiceError("analytics", str(e))
    
    async def get_student_alert(
        self,
        student_id: str,
        tenant_id: str,
    ) -> dict:
        """Fetch student-specific alert."""
        params = {"tenant_id": tenant_id}
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/v1/analytics/student/{student_id}/alert",
                    params=params,
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            raise DownstreamServiceError("analytics", str(e))
    
    async def get_teacher_effectiveness(
        self,
        teacher_id: str,
        subject_id: str,
        tenant_id: str,
    ) -> dict:
        """Fetch teacher effectiveness metrics."""
        params = {"tenant_id": tenant_id, "subject_id": subject_id}
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/v1/analytics/teacher/{teacher_id}/effectiveness",
                    params=params,
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            raise DownstreamServiceError("analytics", str(e))
    
    async def compare_teachers(
        self,
        subject_id: str,
        tenant_id: str,
    ) -> dict:
        """Compare teachers by subject."""
        params = {"tenant_id": tenant_id, "subject_id": subject_id}
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/v1/analytics/teachers/compare",
                    params=params,
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            raise DownstreamServiceError("analytics", str(e))
    
    async def health_check(self) -> bool:
        """Check if analytics service is healthy."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base_url}/v1/health")
                response.raise_for_status()
                return True
        except Exception:
            return False
    
    def _filter_subject(self, subject: dict, min_score: float, max_score: float) -> bool:
        """Apply score filters."""
        mean = subject.get("descriptive", {}).get("mean")
        if mean is None:
            return False
        
        if min_score is not None and mean < min_score:
            return False
        if max_score is not None and mean > max_score:
            return False
        
        return True