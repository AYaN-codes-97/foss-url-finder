import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import EnhancedRepositoryCard from './components/EnhancedRepositoryCard';
import './App.css';

function App() {
  const [projectName, setProjectName] = useState('');
  const [version, setVersion] = useState('');
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);
  const [error, setError] = useState(null);
  const [aiStatus, setAiStatus] = useState(null);

  const checkHealth = async () => {
    try {
      const response = await fetch('http://127.0.0.1:8000/health', {
        method: 'GET',
        headers: {
          'Accept': 'application/json',
        },
      });
      const data = await response.json();
      setAiStatus(data);
    } catch (err) {
      setAiStatus({ ollama: 'disconnected', gemini: 'disconnected', message: 'Backend not running' });
    }
  };

  React.useEffect(() => {
    checkHealth();
  }, []);

  const handleSearch = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResults(null);

    try {
      const requestBody = {
        project_name: projectName,
        version: version || null,
      };
      
      const response = await fetch('http://127.0.0.1:8000/search', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
        body: JSON.stringify(requestBody),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || 'No repositories found');
      }

      const data = await response.json();
      setResults(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleClear = () => {
    setProjectName('');
    setVersion('');
    setResults(null);
    setError(null);
  };

  return (
    <div className="app-wrapper">
      {/* Animated Background */}
      <div className="background-animation">
        <div className="gradient-orb orb-1"></div>
        <div className="gradient-orb orb-2"></div>
        <div className="gradient-orb orb-3"></div>
      </div>

      {/* Header */}
      <header className="app-header">
        <div className="header-content">
          <div className="logo-section">
            <div className="logo-icon">
              <svg width="40" height="40" viewBox="0 0 40 40" fill="none">
                <defs>
                  <linearGradient id="logoGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#667eea" />
                    <stop offset="100%" stopColor="#764ba2" />
                  </linearGradient>
                </defs>
                <rect width="40" height="40" rx="10" fill="url(#logoGradient)"/>
                <path d="M12 20L18 14L24 20L18 26L12 20Z" fill="white" opacity="0.9"/>
                <path d="M18 20L24 14L30 20L24 26L18 20Z" fill="white" opacity="0.6"/>
              </svg>
            </div>
            <div className="logo-text">
              <h1>FOSS Finder</h1>
              <p>Discover Open Source Excellence</p>
            </div>
          </div>
          <div className={`status-badge ${(aiStatus?.ollama === 'connected' || aiStatus?.gemini === 'connected') ? 'active' : 'inactive'}`}>
            <span className="pulse-dot"></span>
            <span>
              AI {aiStatus?.ollama === 'connected' ? 'Online (Ollama)' : 
                  aiStatus?.gemini === 'connected' ? 'Online (Gemini)' : 'Offline'}
            </span>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="main-container">
        {/* Hero Section */}
        <div className="hero-section">
          <h2 className="hero-title">Find Your Perfect Open Source Solution</h2>
          <p className="hero-description">
            Search across GitHub, GitLab, and SourceForge with AI-powered insights to discover 
            the most reliable repositories for your projects
          </p>
        </div>

        {/* Search Box */}
        <div className="search-container">
          <form onSubmit={handleSearch} className="search-box">
            <div className="search-header">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                <circle cx="11" cy="11" r="8" strokeWidth="2"/>
                <path d="M21 21L16.65 16.65" strokeWidth="2" strokeLinecap="round"/>
              </svg>
              <h3>Search Parameters</h3>
            </div>
            
            <div className="search-body">
              <div className="input-group">
                <label htmlFor="project" className="input-label">
                  Project Name
                  <span className="required-star">*</span>
                </label>
                <div className="input-wrapper">
                  <svg className="input-icon" width="20" height="20" viewBox="0 0 20 20" fill="currentColor">
                    <path d="M10 2a8 8 0 100 16 8 8 0 000-16zM8 10a2 2 0 114 0 2 2 0 01-4 0z"/>
                  </svg>
                  <input
                    id="project"
                    type="text"
                    value={projectName}
                    onChange={(e) => setProjectName(e.target.value)}
                    placeholder="e.g., react, kubernetes, tensorflow"
                    className="styled-input"
                    required
                  />
                </div>
                <span className="input-hint">Enter the name of any open source project</span>
              </div>

              <div className="input-group">
                <label htmlFor="version" className="input-label">
                  Version
                  <span className="optional-tag">Optional</span>
                </label>
                <div className="input-wrapper">
                  <svg className="input-icon" width="20" height="20" viewBox="0 0 20 20" fill="currentColor">
                    <path d="M6 2a2 2 0 00-2 2v12a2 2 0 002 2h8a2 2 0 002-2V7.414A2 2 0 0015.414 6L12 2.586A2 2 0 0010.586 2H6z"/>
                  </svg>
                  <input
                    id="version"
                    type="text"
                    value={version}
                    onChange={(e) => setVersion(e.target.value)}
                    placeholder="e.g., 18.2.0, v1.5.0, latest"
                    className="styled-input"
                  />
                </div>
                <span className="input-hint">Specify a version to find exact releases</span>
              </div>
            </div>

            <div className="search-footer">
              <button 
                type="button" 
                onClick={handleClear}
                className="btn btn-secondary"
                disabled={loading}
              >
                <svg width="18" height="18" viewBox="0 0 18 18" fill="currentColor">
                  <path d="M6 2a2 2 0 00-2 2v12a2 2 0 002 2h6a2 2 0 002-2V4a2 2 0 00-2-2H6zM7 5a1 1 0 011-1h2a1 1 0 110 2H8a1 1 0 01-1-1z"/>
                </svg>
                Clear
              </button>
              <button 
                type="submit" 
                disabled={loading || !projectName}
                className="btn btn-primary"
              >
                {loading ? (
                  <>
                    <div className="spinner"></div>
                    <span>Searching...</span>
                  </>
                ) : (
                  <>
                    <svg width="18" height="18" viewBox="0 0 18 18" fill="currentColor">
                      <path d="M8 15A7 7 0 118 1a7 7 0 010 14zm0-10a3 3 0 100 6 3 3 0 000-6z"/>
                    </svg>
                    <span>Search Repositories</span>
                  </>
                )}
              </button>
            </div>
          </form>
        </div>

        {/* Error Message */}
        {error && (
          <div className="alert alert-error">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
              <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-2h2v2zm0-4h-2V7h2v6z"/>
            </svg>
            <div className="alert-content">
              <strong>Search Failed</strong>
              <p>{error}</p>
            </div>
          </div>
        )}

        {/* Results */}
        {results && (
          <div className="results-section">
            {/* Results Header */}
            <div className="results-header">
              <div className="results-title-section">
                <h2 className="results-title">Search Results</h2>
                <p className="results-subtitle">
                  Found <span className="highlight">{results.repositories.length}</span> repositories 
                  for <span className="highlight">"{results.project_name}"</span>
                  {results.version && <span> • Version: <span className="highlight">{results.version}</span></span>}
                </p>
              </div>
            </div>

            {/* AI Analysis */}
            {results.ai_analysis && (
              <div className="ai-card">
                <div className="ai-header">
                  <div className="ai-icon">
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
                      <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/>
                    </svg>
                  </div>
                  <div>
                    <h3>AI-Powered Analysis</h3>
                    <p>Intelligent insights from our local AI engine</p>
                  </div>
                </div>
                <div className="ai-body">
                  <p>{results.ai_analysis}</p>
                </div>
              </div>
            )}

            {/* Enhanced Repository Grid */}
            <div className="repo-grid">
              {results.repositories.map((repo, index) => (
                <EnhancedRepositoryCard key={index} repo={repo} />
              ))}
            </div>
          </div>
        )}

        {/* Empty State */}
        {!results && !error && !loading && (
          <div className="empty-state">
            <div className="empty-icon">
              <svg width="120" height="120" viewBox="0 0 120 120" fill="none">
                <circle cx="60" cy="60" r="55" stroke="url(#emptyGradient)" strokeWidth="4" strokeDasharray="8 8"/>
                <defs>
                  <linearGradient id="emptyGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#667eea" />
                    <stop offset="100%" stopColor="#764ba2" />
                  </linearGradient>
                </defs>
                <path d="M45 60L55 50L65 60L55 70L45 60Z" fill="#667eea" opacity="0.3"/>
                <path d="M55 60L65 50L75 60L65 70L55 60Z" fill="#764ba2" opacity="0.3"/>
              </svg>
            </div>
            <h3 className="empty-title">Ready to Discover</h3>
            <p className="empty-text">
              Enter a project name above to search across multiple platforms<br/>
              and get AI-powered recommendations instantly
            </p>
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="app-footer">
        <div className="footer-content">
          <p className="footer-text">
            Powered by <span className="gradient-text">
              {aiStatus?.primary_ai === 'ollama' ? 'Ollama (Local AI)' : 
               aiStatus?.primary_ai === 'gemini' ? 'Gemini AI (Cloud)' : 'Local + Cloud AI'}
            </span> • 
            Searching <strong>GitHub</strong>, <strong>GitLab</strong> & <strong>SourceForge</strong>
          </p>
          <p className="footer-subtext">Built with ❤️ </p>
        </div>
      </footer>
    </div>
  );
}

export default App;