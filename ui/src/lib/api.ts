declare global {
  interface Window {
    APP_CONFIG: {
      API_BASE_URL: string;
    };
  }
}

const API_BASE_URL = window.APP_CONFIG?.API_BASE_URL || "http://127.0.0.1:8000/api/survey";

export async function startSurvey(browserId: string) {
  const response = await fetch(`${API_BASE_URL}/start/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ browser_id: browserId }),
  });

  if (!response.ok) {
    throw new Error(`Failed to start survey: ${response.statusText}`);
  }

  return response.json();
}

export async function submitSurvey(data: any) {
  const response = await fetch(`${API_BASE_URL}/submit/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new Error(`Failed to submit survey: ${response.statusText}`);
  }

  return response.json();
}

export async function saveDemographics(browserId: string, demographicInfo: any) {
  const response = await fetch(`${API_BASE_URL}/demographics/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ 
        browser_id: browserId,
        demographic_info: demographicInfo 
    }),
  });

  if (!response.ok) {
    throw new Error(`Failed to save demographics: ${response.statusText}`);
  }

  return response.json();
}

export async function submitContactMessage(data: { email?: string | null ; subject: string; message: string; }) {
  const response = await fetch(`${API_BASE_URL}/contact/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      email: data.email,
      subject: data.subject, // Map title to subject if needed, or update frontend to use subject
      message: data.message  // Map body to message if needed
    }),
  });

  if (!response.ok) {
    throw new Error(`Failed to send message: ${response.statusText}`);
  }

  return response.json();
}

export async function enterLottery(email: string, country: string, browserId: string) {
  const response = await fetch(`${API_BASE_URL}/lottery/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, country, browser_id: browserId }),
  });

  if (!response.ok) {
    throw new Error(`Failed to enter lottery: ${response.statusText}`);
  }

  return response.json();
}

export async function getStats() {
  // Use /api/stats/ endpoint
  const baseUrl = API_BASE_URL.replace(/\/survey\/?$/, "");
  const response = await fetch(`${baseUrl}/stats/`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
    },
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch statistics: ${response.statusText}`);
  }

  return response.json();
}
