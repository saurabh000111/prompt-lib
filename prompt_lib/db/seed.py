from prompt_lib.models import PromptCreateInput

SEED_PROMPTS = [
    PromptCreateInput(
        title="REST API CRUD Endpoint",
        prompt="Create a RESTful API endpoint with full CRUD operations.\nRequirements:\n- GET (list with pagination + filtering), GET by ID, POST (create), PUT (update), DELETE\n- Input validation with proper error messages\n- Proper HTTP status codes (200, 201, 400, 404, 500)\n- Error handling middleware\n- Request/Response interfaces\n- Add docstrings/comments for all public methods",
        use_case="When you need to create a new REST API resource with standard CRUD operations, including pagination, filtering, validation, and error handling.",
        tags=["api", "rest", "crud", "backend", "endpoint"],
        domain="backend",
        complexity="medium",
        constraints=["Follow RESTful naming conventions", "Use async/await for all async operations"]
    ),
    PromptCreateInput(
        title="React Form with Validation",
        prompt="Create a React form component with client-side validation.\nRequirements:\n- Form with controlled inputs\n- Real-time field validation with error messages\n- Submit handler with loading state\n- Success/error feedback to user\n- Accessible form labels and ARIA attributes\n- Responsive layout",
        use_case="When you need a form in React with input validation, error handling, loading states, and accessibility support.",
        tags=["react", "form", "validation", "frontend", "component", "ui"],
        domain="frontend",
        complexity="medium",
        constraints=["Must be accessible (WCAG 2.1 AA)"]
    ),
    PromptCreateInput(
        title="Authentication Flow (JWT)",
        prompt="Implement a JWT-based authentication system.\nRequirements:\n- User registration with password hashing (bcrypt)\n- Login endpoint returning access + refresh tokens\n- Token verification middleware\n- Refresh token rotation\n- Protected route middleware\n- Logout (token blacklisting)\n- Password strength validation",
        use_case="When implementing user authentication with JWT tokens, including registration, login, token refresh, and protected routes.",
        tags=["auth", "jwt", "login", "registration", "security", "backend", "middleware"],
        domain="auth",
        complexity="high",
        constraints=["Never store plain-text passwords", "Access token expiry < 15 minutes", "Use HTTP-only cookies for refresh tokens"]
    ),
    PromptCreateInput(
        title="OAuth Social Login",
        prompt="Implement OAuth 2.0 social login integration.\nRequirements:\n- OAuth flow with authorization code grant\n- Support for multiple providers (Google, GitHub, etc.)\n- User profile creation/linking from OAuth data\n- Session management after OAuth callback\n- Error handling for denied permissions\n- Account linking for existing users",
        use_case="When adding social login (Google, GitHub, etc.) to an application using OAuth 2.0 authorization code flow.",
        tags=["oauth", "social-login", "google", "github", "auth", "frontend", "backend"],
        domain="auth",
        complexity="high",
        constraints=["Use PKCE for public clients", "Validate state parameter to prevent CSRF"]
    ),
    PromptCreateInput(
        title="Database Migration Script",
        prompt="Create a database migration with rollback support.\nRequirements:\n- Up migration (apply changes)\n- Down migration (rollback changes)\n- Migration naming with timestamp\n- Schema change tracking\n- Safe column additions/removals\n- Data transformation if needed\n- Idempotent execution",
        use_case="When you need to create a database schema change with safe rollback capability.",
        tags=["database", "migration", "schema", "sql", "backend"],
        domain="database",
        complexity="medium",
        constraints=["Must be idempotent", "Must have rollback"]
    ),
    PromptCreateInput(
        title="Unit Test Suite",
        prompt="Write a comprehensive unit test suite for the given module.\nRequirements:\n- Test all public methods/functions\n- Cover happy path, edge cases, and error cases\n- Mock external dependencies\n- Use descriptive test names (should/when/given pattern)\n- Achieve >= 80% code coverage\n- Test async operations properly",
        use_case="When you need to create unit tests for an existing module, covering happy paths, edge cases, and error handling.",
        tags=["testing", "unit-test", "pytest", "jest", "mocking", "coverage"],
        domain="testing",
        complexity="medium",
        constraints=["Minimum 80% code coverage", "No test interdependencies"]
    ),
    PromptCreateInput(
        title="Responsive Dashboard Layout",
        prompt="Create a responsive dashboard layout with sidebar navigation.\nRequirements:\n- Collapsible sidebar with navigation links\n- Header with user profile and notifications\n- Main content area with card grid\n- Mobile-first responsive design\n- Dark mode support\n- Smooth transitions for sidebar toggle",
        use_case="When building an admin dashboard or analytics page with sidebar navigation, responsive layout, and dark mode.",
        tags=["dashboard", "layout", "responsive", "sidebar", "frontend", "ui", "css"],
        domain="frontend",
        complexity="medium",
        constraints=["Mobile-first approach", "Must support dark mode"]
    ),
    PromptCreateInput(
        title="File Upload with Progress",
        prompt="Implement file upload functionality with progress tracking.\nRequirements:\n- Drag-and-drop upload area\n- File type and size validation\n- Upload progress bar\n- Multiple file support\n- Cancel upload capability\n- Preview for image files",
        use_case="When implementing file upload with drag-and-drop, progress tracking, validation, and preview capabilities.",
        tags=["upload", "file", "drag-drop", "progress", "frontend", "backend", "storage"],
        domain="fullstack",
        complexity="medium",
        constraints=["Max file size validation", "Allowed file types whitelist"]
    ),
    PromptCreateInput(
        title="WebSocket Real-time Chat",
        prompt="Build a real-time chat feature using WebSockets.\nRequirements:\n- WebSocket server setup\n- Client connection management\n- Message broadcasting to rooms/channels\n- User typing indicators\n- Online/offline status\n- Message history persistence\n- Reconnection handling with exponential backoff",
        use_case="When building real-time chat, live notifications, or any feature requiring bidirectional communication.",
        tags=["websocket", "chat", "realtime", "backend", "frontend"],
        domain="fullstack",
        complexity="high",
        constraints=["Handle disconnections gracefully", "Implement heartbeat ping/pong"]
    ),
    PromptCreateInput(
        title="Pagination with Infinite Scroll",
        prompt="Implement pagination with infinite scroll and loading states.\nRequirements:\n- Cursor-based or offset pagination API\n- Intersection Observer for scroll detection\n- Loading skeleton while fetching\n- Error state with retry button\n- \"No more items\" end state\n- Cache previously loaded pages",
        use_case="When displaying large lists of data with infinite scroll, loading skeletons, and pagination.",
        tags=["pagination", "infinite-scroll", "list", "frontend", "performance", "ui"],
        domain="frontend",
        complexity="medium",
        constraints=["Cache loaded pages to avoid refetching"]
    ),
    PromptCreateInput(
        title="Error Boundary and Global Error Handler",
        prompt="Implement comprehensive error handling for the application.\nRequirements:\n- Global UI Error Boundary component\n- Global unhandled promise rejection handler\n- API error interceptor with retry logic\n- User-friendly error messages\n- Error logging to external service\n- Fallback UI for crashed components",
        use_case="When setting up global error handling, error boundaries, and error logging for an application.",
        tags=["error-handling", "error-boundary", "logging", "frontend"],
        domain="frontend",
        complexity="medium",
        constraints=["Never expose stack traces to users", "Log all errors to monitoring service"]
    ),
    PromptCreateInput(
        title="CI/CD Pipeline Configuration",
        prompt="Create a CI/CD pipeline configuration for automated testing and deployment.\nRequirements:\n- Lint and type/format-check on every PR\n- Run unit and integration tests\n- Build step with artifact caching\n- Deploy to staging on merge to develop\n- Deploy to production on merge to main\n- Secret management",
        use_case="When setting up automated CI/CD pipeline for testing, building, and deploying an application.",
        tags=["cicd", "pipeline", "github-actions", "deployment", "devops", "automation"],
        domain="devops",
        complexity="medium",
        constraints=["Separate staging and production environments"]
    ),
    PromptCreateInput(
        title="Rate Limiter Middleware",
        prompt="Implement rate limiting middleware for API protection.\nRequirements:\n- Configurable rate limits (requests per window)\n- Sliding window algorithm\n- Per-user and per-IP limiting\n- Custom response headers (X-RateLimit-*)\n- Whitelist for trusted IPs",
        use_case="When you need to protect API endpoints from abuse with configurable rate limiting.",
        tags=["rate-limit", "middleware", "security", "api", "backend", "redis"],
        domain="backend",
        complexity="medium",
        constraints=["Use sliding window algorithm", "Include rate limit headers in response"]
    ),
    PromptCreateInput(
        title="Search with Autocomplete",
        prompt="Build a search feature with autocomplete suggestions.\nRequirements:\n- Debounced search input\n- Autocomplete dropdown with keyboard navigation\n- Highlight matching text in suggestions\n- Recent searches history\n- Search results with filters and sorting",
        use_case="When implementing a search feature with autocomplete, debouncing, keyboard navigation, and result filtering.",
        tags=["search", "autocomplete", "frontend", "ui", "debounce", "filter"],
        domain="frontend",
        complexity="medium",
        constraints=["Debounce delay 300ms", "Support keyboard navigation (arrow keys + enter)"]
    ),
    PromptCreateInput(
        title="Data Export (CSV/PDF)",
        prompt="Implement data export functionality in CSV and PDF formats.\nRequirements:\n- Export selected or all records\n- CSV generation with proper escaping\n- PDF generation with formatted tables\n- Large dataset streaming (avoid memory issues)\n- Progress indication for large exports\n- File download trigger",
        use_case="When users need to export data from the application in CSV or PDF format.",
        tags=["export", "csv", "pdf", "download", "data", "backend", "frontend"],
        domain="fullstack",
        complexity="medium",
        constraints=["Stream large datasets", "Properly escape CSV special characters"]
    )
]
