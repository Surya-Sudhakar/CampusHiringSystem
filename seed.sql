USE campus_hiring;

INSERT INTO companies (company_name, min_cgpa, max_arrears, required_skills, description)
VALUES
('TCS', 7.0, 2, 'Python, SQL, Communication', 'Entry-level software and support roles.'),
('Infosys', 6.5, 3, 'Java, SQL, Problem Solving', 'Graduate trainee opportunities.'),
('Wipro', 6.0, 5, 'HTML, CSS, Testing', 'Campus hiring for technical support and development.'),
('Accenture', 7.5, 0, 'Python, Cloud, Communication', 'Technology consulting and engineering roles.'),
('Capgemini', 6.5, 2, 'Java, Web, SQL', 'Analyst and software engineering roles.')
AS new
ON DUPLICATE KEY UPDATE
min_cgpa=new.min_cgpa,
max_arrears=new.max_arrears,
required_skills=new.required_skills,
description=new.description;
