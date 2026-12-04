from typing import Any, Dict, List, Optional

import httpx
from django.conf import settings


class APIError(Exception):
    """Error controlado al comunicarse con el microservicio FastAPI."""

    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class TechGearAPIClient:
    """Cliente HTTP (httpx) para consumir taller2_api desde Django."""

    def __init__(self, base_url: Optional[str] = None, timeout: float = 25.0):
        self.base_url = (base_url or settings.API_BASE_URL).rstrip("/")
        self.timeout = timeout

    def _headers(self, token: Optional[str] = None) -> Dict[str, str]:
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _extract_error(self, response: httpx.Response) -> str:
        try:
            data = response.json()
            detail = data.get("detail")
            if isinstance(detail, str):
                return detail
            if isinstance(detail, list) and detail:
                first = detail[0]
                if isinstance(first, dict):
                    loc = " -> ".join(str(x) for x in first.get("loc", []))
                    msg = first.get("msg", "Error de validación")
                    return f"{loc}: {msg}" if loc else msg
            return str(data)
        except Exception:
            return f"Error HTTP {response.status_code} desde la API."

    def _request(
        self,
        method: str,
        path: str,
        *,
        token: Optional[str] = None,
        json_data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Any:
        url = f"{self.base_url}{path}"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.request(
                    method=method,
                    url=url,
                    headers=self._headers(token),
                    json=json_data,
                    params=params,
                )
        except httpx.ConnectError as exc:
            raise APIError(
                f"No se pudo conectar con la API en {self.base_url}. "
                "Verifica que uvicorn esté ejecutándose.",
                status_code=503,
            ) from exc
        except httpx.TimeoutException as exc:
            raise APIError(
                "Tiempo de espera agotado al consultar la API TechGear.",
                status_code=504,
            ) from exc
        except httpx.HTTPError as exc:
            raise APIError(f"Error de red al consultar la API: {exc}", status_code=502) from exc

        if response.status_code >= 400:
            raise APIError(self._extract_error(response), status_code=response.status_code)

        if not response.content:
            return None
        return response.json()

    # --- Auth ---
    def register(self, username: str, password: str, rol: str = "cliente") -> Dict[str, Any]:
        return self._request(
            "POST",
            "/api/auth/register",
            json_data={"username": username, "password": password, "rol": rol},
        )

    def login(self, username: str, password: str) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/api/auth/login",
            json_data={"username": username, "password": password},
        )

    # --- Productos ---
    def list_products(
        self, categoria: Optional[str] = None, query: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        params: Dict[str, Any] = {}
        if categoria:
            params["categoria"] = categoria
        if query:
            params["q"] = query
        return self._request("GET", "/api/productos", params=params)

    def get_product(self, producto_id: str) -> Dict[str, Any]:
        return self._request("GET", f"/api/productos/{producto_id}")

    def create_product(self, token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/productos", token=token, json_data=payload)

    def update_product(
        self, token: str, producto_id: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        return self._request("PUT", f"/api/productos/{producto_id}", token=token, json_data=payload)

    def delete_product(self, token: str, producto_id: str) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/productos/{producto_id}", token=token)

    def seed_products(self, token: str) -> List[Dict[str, Any]]:
        return self._request("POST", "/api/productos/seed", token=token)

    # --- Pedidos ---
    def create_order(self, token: str, productos_ids: List[str]) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/api/pedidos",
            token=token,
            json_data={"productos_ids": productos_ids},
        )

    def list_orders(self, token: str) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/pedidos", token=token)

    def update_order_status(self, token: str, pedido_id: str, estado: str) -> Dict[str, Any]:
        return self._request(
            "PATCH",
            f"/api/pedidos/{pedido_id}/estado",
            token=token,
            json_data={"estado": estado},
        )


api_client = TechGearAPIClient()
