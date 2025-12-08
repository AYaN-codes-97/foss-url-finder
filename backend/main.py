from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import httpx
import asyncio
from typing import List, Dict, Optional
import json
import google.generativeai as genai
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = FastAPI(title="FOSS URL Finder")

# Configure AI Services (Ollama first, Gemini fallback)
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for debugging
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class SearchRequest(BaseModel):
    project_name: str
    version: Optional[str] = None

class LicenseInfo(BaseModel):
    name: str
    spdx_id: str  # SPDX identifier for compliance tracking
    osi_approved: bool = False  # OSI approval status
    commercial_use: bool = False  # Can be used commercially
    copyleft: bool = False  # Copyleft requirement

class SecurityInfo(BaseModel):
    has_vulnerabilities: bool = False
    last_updated: Optional[str] = None
    security_policy_exists: bool = False
    risk_level: str = "unknown"  # low, medium, high, unknown

class PopularityMetrics(BaseModel):
    stars: int = 0
    forks: int = 0
    last_commit: Optional[str] = None
    maintenance_status: str = "unknown"  # active, maintained, stale, abandoned

class Repository(BaseModel):
    name: str
    url: str
    type: str
    version: Optional[str] = None
    # Enhanced fields
    description: Optional[str] = None
    license_info: Optional[LicenseInfo] = None
    security_info: Optional[SecurityInfo] = None
    popularity_metrics: Optional[PopularityMetrics] = None
    primary_language: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    ai_insights: Optional[str] = None  # Repository-specific insights

class SearchResponse(BaseModel):
    project_name: str
    version: Optional[str]
    repositories: List[Repository]
    ai_analysis: Optional[str] = None

# Enhanced repository search functions
async def get_license_info(client: httpx.AsyncClient, repo_full_name: str) -> Optional[LicenseInfo]:
    """Extract detailed license information"""
    try:
        license_url = f"https://api.github.com/repos/{repo_full_name}/license"
        response = await client.get(license_url)
        if response.status_code == 200:
            license_data = response.json()
            license_content = license_data.get('license', {})
            
            spdx_id = license_content.get('spdx_id', 'Unknown')
            return LicenseInfo(
                name=license_content.get('name', 'Unknown'),
                spdx_id=spdx_id,
                osi_approved=spdx_id in ['MIT', 'Apache-2.0', 'GPL-3.0', 'GPL-2.0', 'BSD-3-Clause', 'BSD-2-Clause'],
                commercial_use=spdx_id in ['MIT', 'Apache-2.0', 'BSD-3-Clause', 'BSD-2-Clause'],
                copyleft=spdx_id in ['GPL-3.0', 'GPL-2.0', 'AGPL-3.0']
            )
    except Exception as e:
        print(f"License extraction error: {e}")
    return None

async def get_security_info(client: httpx.AsyncClient, repo_full_name: str) -> SecurityInfo:
    """Get security advisories and vulnerability data"""
    try:
        # GitHub Security Advisories API
        advisories_url = f"https://api.github.com/repos/{repo_full_name}/security-advisories"
        response = await client.get(advisories_url)
        
        advisories = []
        vulnerabilities_count = 0
        
        if response.status_code == 200:
            advisory_data = response.json()
            vulnerabilities_count = len(advisory_data)
            advisories = [
                {
                    "id": adv.get("ghsa_id", ""),
                    "summary": adv.get("summary", ""),
                    "severity": adv.get("severity", ""),
                    "published_at": adv.get("published_at", "")
                }
                for adv in advisory_data[:5]  # Limit to 5 most recent
            ]
        
        # Calculate risk level based on vulnerabilities
        if vulnerabilities_count == 0:
            risk_level = "low"
        elif vulnerabilities_count <= 2:
            risk_level = "medium"
        else:
            risk_level = "high"
        
        return SecurityInfo(
            has_vulnerabilities=vulnerabilities_count > 0,
            security_policy_exists=False,  # Would need separate API call
            risk_level=risk_level,
            last_updated=None  # Would need to check for security updates
        )
    except Exception as e:
        print(f"Security info error: {e}")
        return SecurityInfo(
            has_vulnerabilities=False,
            security_policy_exists=False,
            risk_level="unknown"
        )

async def calculate_activity_score(stars: int, forks: int, watchers: int, updated_at: str) -> float:
    """Calculate repository activity score"""
    try:
        from datetime import datetime, timezone
        import math
        
        # Parse last update
        last_update = datetime.fromisoformat(updated_at.replace('Z', '+00:00'))
        days_since_update = (datetime.now(timezone.utc) - last_update).days
        
        # Calculate base score from popularity metrics
        popularity_score = math.log(stars + 1) * 0.4 + math.log(forks + 1) * 0.3 + math.log(watchers + 1) * 0.3
        
        # Apply recency penalty
        recency_factor = max(0.1, 1.0 - (days_since_update / 365))
        
        return min(10.0, popularity_score * recency_factor)
    except:
        return 0.0

async def calculate_maintenance_status(last_commit: Optional[str]) -> str:
    """Calculate maintenance status for FOSS compliance"""
    if not last_commit:
        return "unknown"
    
    try:
        from datetime import datetime, timezone
        
        last_update = datetime.fromisoformat(last_commit.replace('Z', '+00:00'))
        days_since_update = (datetime.now(timezone.utc) - last_update).days
        
        if days_since_update <= 30:
            return "active"
        elif days_since_update <= 180:
            return "maintained"
        elif days_since_update <= 365:
            return "stale"
        else:
            return "abandoned"
    except:
        return "unknown"

async def search_github(project_name: str, version: Optional[str] = None) -> List[Repository]:
    """Search GitHub for FOSS projects - fast basic search without enhanced details"""
    repos = []
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            # Search repositories
            url = f"https://api.github.com/search/repositories?q={project_name}+in:name+fork:true&sort=stars&order=desc&per_page=5"
            response = await client.get(url)
            
            if response.status_code == 200:
                data = response.json()
                
                # Process each repository with basic info only
                for item in data.get('items', []):
                    repo_full_name = item['full_name']
                    repo_url = item['html_url']
                    
                    # Calculate basic popularity metrics (no API calls)
                    last_commit = item.get('updated_at')
                    maintenance_status = await calculate_maintenance_status(last_commit)
                    
                    popularity_metrics = PopularityMetrics(
                        stars=item.get('stargazers_count', 0),
                        forks=item.get('forks_count', 0),
                        last_commit=last_commit,
                        maintenance_status=maintenance_status
                    )
                    
                    # Basic license info from search results
                    license_data = item.get("license", {})
                    license_name = license_data.get("name", "Unknown") if license_data else "Unknown"
                    spdx_id = license_data.get("spdx_id", "") if license_data else ""
                    
                    basic_license_info = LicenseInfo(
                        name=license_name,
                        spdx_id=spdx_id,
                        osi_approved=spdx_id in ['MIT', 'Apache-2.0', 'GPL-3.0', 'GPL-2.0', 'BSD-3-Clause', 'BSD-2-Clause'],
                        commercial_use=spdx_id in ['MIT', 'Apache-2.0', 'BSD-3-Clause', 'BSD-2-Clause'],
                        copyleft=spdx_id in ['GPL-3.0', 'GPL-2.0', 'AGPL-3.0']
                    )
                    
                    # Default security info (will be enhanced on-demand)
                    basic_security_info = SecurityInfo(
                        has_vulnerabilities=False,
                        last_updated=item.get('updated_at'),
                        security_policy_exists=False,
                        risk_level="unknown"
                    )
                    
                    # Try to get release info if version specified (minimal API usage)
                    release_info = None
                    if version:
                        try:
                            releases_url = f"https://api.github.com/repos/{repo_full_name}/releases"
                            rel_response = await client.get(releases_url)
                            if rel_response.status_code == 200:
                                releases = rel_response.json()
                                for release in releases:
                                    if version in release['tag_name']:
                                        release_info = release['tag_name']
                                        repo_url = release['html_url']
                                        break
                        except:
                            pass
                    
                    repos.append(Repository(
                        name=repo_full_name,
                        url=repo_url,
                        type="GitHub",
                        version=release_info,
                        description=item.get('description', ''),
                        license_info=basic_license_info,
                        security_info=basic_security_info,
                        popularity_metrics=popularity_metrics,
                        primary_language=item.get('language', ''),
                        created_at=item.get('created_at'),
                        updated_at=item.get('updated_at')
                    ))
    except Exception as e:
        print(f"GitHub search error: {e}")
    
    return repos

async def search_gitlab(project_name: str, version: Optional[str] = None) -> List[Repository]:
    """Search GitLab for FOSS projects"""
    repos = []
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            url = f"https://gitlab.com/api/v4/projects?search={project_name}&order_by=stars&per_page=5"
            response = await client.get(url)
            
            if response.status_code == 200:
                data = response.json()
                for item in data:
                    repo_url = item['web_url']
                    
                    # Try to get tags if version specified
                    tag_info = None
                    if version:
                        try:
                            tags_url = f"https://gitlab.com/api/v4/projects/{item['id']}/repository/tags"
                            tag_response = await client.get(tags_url)
                            if tag_response.status_code == 200:
                                tags = tag_response.json()
                                for tag in tags:
                                    if version in tag['name']:
                                        tag_info = tag['name']
                                        break
                        except:
                            pass
                    
                    repos.append(Repository(
                        name=item['path_with_namespace'],
                        url=repo_url,
                        type="GitLab",
                        version=tag_info
                    ))
    except Exception as e:
        print(f"GitLab search error: {e}")
    
    return repos

async def search_sourceforge(project_name: str) -> List[Repository]:
    """Search SourceForge for FOSS projects"""
    repos = []
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            url = f"https://sourceforge.net/rest/search/?q={project_name}&limit=5"
            response = await client.get(url)
            
            if response.status_code == 200:
                data = response.json()
                for item in data.get('docs', []):
                    if item.get('type') == 'project':
                        repos.append(Repository(
                            name=item.get('title', ''),
                            url=item.get('url', ''),
                            type="SourceForge",
                            version=None
                        ))
    except Exception as e:
        print(f"SourceForge search error: {e}")
    
    return repos

async def generate_repository_insights(repo: Repository) -> str:
    """Generate detailed, repository-specific AI insights"""
    try:
        if not GEMINI_API_KEY:
            return "## 🤖 AI Insights\n\nAI analysis unavailable (GEMINI_API_KEY not configured)"
        
        # Build comprehensive context for analysis
        context_parts = [
            f"**Repository**: {repo.name}",
            f"**Platform**: {repo.type}",
            f"**Description**: {repo.description or 'No description available'}",
            f"**Primary Language**: {repo.primary_language or 'Unknown'}",
        ]
        
        if repo.popularity_metrics:
            context_parts.extend([
                f"**Stars**: {repo.popularity_metrics.stars:,}",
                f"**Forks**: {repo.popularity_metrics.forks:,}",
                f"**Maintenance Status**: {repo.popularity_metrics.maintenance_status}",
                f"**Last Commit**: {repo.popularity_metrics.last_commit or 'Unknown'}"
            ])
        
        if repo.license_info:
            license_details = []
            license_details.append(f"{repo.license_info.name} ({repo.license_info.spdx_id})")
            if repo.license_info.osi_approved:
                license_details.append("OSI Approved")
            if repo.license_info.commercial_use:
                license_details.append("Commercial Use OK")
            if repo.license_info.copyleft:
                license_details.append("Copyleft")
            context_parts.append(f"**License**: {', '.join(license_details)}")
        
        if repo.security_info:
            vuln_text = "No known vulnerabilities" if not repo.security_info.has_vulnerabilities else f"Risk level: {repo.security_info.risk_level}"
            context_parts.append(f"**Security**: {vuln_text}")
        
        context = "\n".join(context_parts)
        
        prompt = f"""Analyze this open-source repository and provide actionable insights:

## Repository Context
{context}

## Analysis Requirements
Provide insights in markdown format with the following sections:

### 🎯 **Quick Recommendation**
- One-line verdict (Recommended/Proceed with Caution/Consider Alternatives)
- Primary reason for the recommendation

### 📊 **Popularity & Health**
- Community adoption and maintenance status
- Activity level and contributor engagement

### 📄 **License Implications**
- Commercial use compatibility
- Key restrictions or requirements

### 🛡️ **Security Assessment**  
- Security posture and vulnerability status
- Maintenance and update practices

### ⚡ **Integration Notes**
- Best practices for implementation
- Common gotchas or considerations

Keep each section to 1-2 sentences, focused on practical developer needs.
Use appropriate emojis and markdown formatting for readability."""

        # Try Ollama first, then Gemini fallback
        try:
            ollama_result = await generate_ollama_insights(prompt)
            if ollama_result and "Local AI" not in ollama_result:
                return ollama_result
            else:
                print("Ollama unavailable, trying Gemini fallback...")
                return await generate_gemini_insights(prompt)
        except Exception as e:
            print(f"AI insights failed: {e}")
            return await generate_gemini_insights(prompt)
            
    except Exception as e:
        print(f"AI insights error: {e}")
        return f"## 🤖 AI Insights\n\nAnalysis unavailable (Error: {str(e)})"

async def generate_ollama_insights(prompt: str) -> str:
    """Primary: Use local Ollama for AI insights"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            # Try common models in order of preference
            models_to_try = ["llama3.2:latest", "llama3.1:latest", "llama2:latest", "mistral:latest", "codellama:latest"]
            
            for model in models_to_try:
                try:
                    response = await client.post(f"{OLLAMA_BASE_URL}/api/generate", json={
                        "model": model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "temperature": 0.7,
                            "num_predict": 800
                        }
                    })
                    
                    if response.status_code == 200:
                        result = response.json().get('response', '')
                        if result and len(result.strip()) > 50:  # Ensure meaningful response
                            return result
                except Exception as model_error:
                    print(f"Model {model} failed: {model_error}")
                    continue
            
            return "## 🤖 AI Insights\n\nLocal AI models unavailable"
                    
    except Exception as e:
        print(f"Ollama error: {e}")
        return "## 🤖 AI Insights\n\nLocal AI service unavailable"

async def generate_gemini_insights(prompt: str) -> str:
    """Fallback: Use Gemini API for AI insights"""
    try:
        if not GEMINI_API_KEY:
            return "## 🤖 AI Insights\n\nNo AI services configured"
        
        model = genai.GenerativeModel('gemini-2.0-flash-exp')
        response = model.generate_content(prompt)
        
        if response.text:
            return response.text
        else:
            return '## 🤖 AI Insights\n\nCloud AI analysis unavailable'
            
    except Exception as e:
        print(f"Gemini error: {e}")
        return f"## 🤖 AI Insights\n\nAnalysis unavailable (Error: {str(e)})"

async def get_enhanced_analysis(project_name: str, version: Optional[str], repos: List[Repository]) -> str:
    """Generate enhanced analysis for the search results"""
    try:
        if not repos:
            return "No repositories found for analysis."
        
        # Get individual insights for top repositories
        repo_insights = []
        for repo in repos[:3]:  # Analyze top 3 repositories
            insights = await generate_repository_insights(repo)
            repo.ai_insights = insights  # Store insights in the repository object
            repo_insights.append(f"## {repo.name}\n{insights}")
        
        # Generate comparative analysis
        comparison_prompt = f"""Compare these {len(repos)} repositories for the project "{project_name}" from a FOSS compliance perspective:

{chr(10).join([f"- **{r.name}** ({r.type}): {r.popularity_metrics.stars if r.popularity_metrics else 0} stars, Maintenance: {r.popularity_metrics.maintenance_status if r.popularity_metrics else 'unknown'}, License: {r.license_info.spdx_id if r.license_info else 'Unknown'}" for r in repos])}

Provide a brief FOSS compliance-focused comparison:
1. **Recommended Choice**: Which repository for FOSS adoption and why
2. **License Compliance**: Key licensing considerations  
3. **Maintenance Risk**: Development activity and sustainability concerns

Keep it concise (3-4 sentences) for quick FOSS decision-making."""

        # Try Ollama first for comparison
        try:
            ollama_comparison = await generate_ollama_insights(comparison_prompt)
            if ollama_comparison and "Local AI" not in ollama_comparison:
                return ollama_comparison
            else:
                # Fallback to Gemini
                gemini_comparison = await generate_gemini_insights(comparison_prompt)
                return gemini_comparison
        except:
            return f"Found {len(repos)} repositories. Individual insights available in each repository card."
            
    except Exception as e:
        print(f"Enhanced analysis error: {e}")
        return f"Analysis error: {str(e)}"

@app.get("/")
async def root():
    return {"message": "FOSS URL Finder API", "status": "running"}

@app.post("/search", response_model=SearchResponse)
async def search_foss(request: SearchRequest):
    """Search for FOSS project across multiple repositories"""
    
    # Run all searches concurrently
    github_task = search_github(request.project_name, request.version)
    gitlab_task = search_gitlab(request.project_name, request.version)
    sourceforge_task = search_sourceforge(request.project_name)
    
    github_repos, gitlab_repos, sourceforge_repos = await asyncio.gather(
        github_task, gitlab_task, sourceforge_task
    )
    
    all_repos = github_repos + gitlab_repos + sourceforge_repos
    
    if not all_repos:
        raise HTTPException(status_code=404, detail="No repositories found")
    
    # Get enhanced AI analysis
    ai_analysis = await get_enhanced_analysis(request.project_name, request.version, all_repos)
    
    return SearchResponse(
        project_name=request.project_name,
        version=request.version,
        repositories=all_repos,
        ai_analysis=ai_analysis
    )

@app.post("/generate-insights")
async def generate_insights_endpoint(repo_data: dict):
    """Generate AI insights for a specific repository on-demand"""
    try:
        print(f"Received repo_data: {repo_data}")
        repo_name = repo_data.get("name", "")
        repo_url = repo_data.get("url", "")
        
        print(f"Extracted repo_name: '{repo_name}', repo_url: '{repo_url}'")
        
        if not repo_name:
            raise HTTPException(status_code=400, detail="Repository name is required")
        
        # Extract owner/repo from full name for GitHub API calls
        if "/" in repo_name:
            owner, repo = repo_name.split("/", 1)
        else:
            raise HTTPException(status_code=400, detail="Invalid repository name format")
        
        async with httpx.AsyncClient(timeout=15.0) as client:
            # Get enhanced license information
            license_info = await get_license_info(client, repo_name)
            
            # Get security information  
            security_info = await get_security_info(client, repo_name)
            
            # Get additional repository details
            repo_api_url = f"https://api.github.com/repos/{repo_name}"
            repo_response = await client.get(repo_api_url)
            
            enhanced_repo_data = {}
            if repo_response.status_code == 200:
                repo_details = repo_response.json()
                enhanced_repo_data = {
                    "name": repo_name,
                    "url": repo_url,
                    "description": repo_details.get("description", ""),
                    "language": repo_details.get("language", ""),
                    "topics": repo_details.get("topics", []),
                    "open_issues": repo_details.get("open_issues_count", 0),
                    "default_branch": repo_details.get("default_branch", "main")
                }
            
            # Generate AI insights with enhanced data
            ai_insights = await get_enhanced_analysis(
                repo_name.split("/")[-1],  # project name
                None,  # version
                [enhanced_repo_data]  # repository data
            )
            
            return {
                "repository": repo_name,
                "license_info": license_info.model_dump() if license_info else None,
                "security_info": security_info.model_dump() if security_info else None,
                "ai_insights": ai_insights,
                "status": "success"
            }
            
    except Exception as e:
        print(f"Error generating insights for {repo_name}: {e}")
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to generate insights: {str(e)}"
        )

@app.get("/health")
async def health_check():
    """Check AI service availability - Ollama first, then Gemini fallback"""
    ollama_status = await check_ollama_status()
    gemini_status = await check_gemini_status()
    
    # Return status with Ollama preference
    if ollama_status["status"] == "connected":
        return {
            "ollama": "connected",
            "gemini": gemini_status["status"], 
            "primary_ai": "ollama",
            "models": ollama_status.get("models", [])
        }
    elif gemini_status["status"] == "connected":
        return {
            "ollama": "disconnected",
            "gemini": "connected",
            "primary_ai": "gemini",
            "model": "gemini-2.0-flash-exp",
            "message": "Using Gemini as fallback"
        }
    else:
        return {
            "ollama": "disconnected",
            "gemini": "disconnected",
            "primary_ai": "none",
            "message": "No AI services available"
        }

async def check_ollama_status():
    """Check if Ollama is running and available"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            if response.status_code == 200:
                models = response.json().get("models", [])
                return {
                    "status": "connected",
                    "models": [m.get("name", "") for m in models]
                }
    except Exception as e:
        print(f"Ollama check failed: {e}")
    
    return {"status": "disconnected", "message": "Ollama not running"}

async def check_gemini_status():
    """Check if Gemini API is available"""
    try:
        if not GEMINI_API_KEY:
            return {"status": "disconnected", "message": "GEMINI_API_KEY not set"}
        
        model = genai.GenerativeModel('gemini-2.0-flash-exp')
        response = model.generate_content("Hello")
        
        if response.text:
            return {"status": "connected", "model": "gemini-2.0-flash-exp"}
        else:
            return {"status": "disconnected", "message": "Gemini API test failed"}
    except Exception as e:
        return {"status": "disconnected", "message": f"Gemini error: {str(e)}"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)