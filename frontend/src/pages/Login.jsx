
import { Link } from "react-router-dom";

function Login() {
    return (
        <div>
            <h1>ARTH Login</h1>

            <p>Welcome to ARTH Project Management Platform</p>

            <input type="email" placeholder="Email Address" />

            <br /><br />

            <input type="password" placeholder="Password" />

            <br /><br />

            <button>Login</button>

            <p>
                Don't have an account?
                <Link to="/register"> Register here</Link>
            </p>
        </div>
    );
}

export default Login;
