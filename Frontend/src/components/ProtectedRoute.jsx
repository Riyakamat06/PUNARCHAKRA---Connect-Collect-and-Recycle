function ProtectedRoute({
  children,
  user,
  allowedRoles = [],
  onUnauthorized
}) {
  // Check whether the user is logged in
  if (!user) {
    return (
      <div className="access-denied">
        <h2>Login Required</h2>
        <p>Please log in to access this page.</p>

        <button onClick={onUnauthorized}>
          Go to Login
        </button>
      </div>
    )
  }

  // Check whether the user's role is allowed
  const userRole = user.role?.toLowerCase()

  const hasAccess =
    allowedRoles.length === 0 ||
    allowedRoles.some(role => role.toLowerCase() === userRole)

  if (!hasAccess) {
    return (
      <div className="access-denied">
        <h2>Access Denied</h2>
        <p>You don't have permission to view this page.</p>

        <button onClick={onUnauthorized}>
          Go Back
        </button>
      </div>
    )
  }

  return children
}

export default ProtectedRoute